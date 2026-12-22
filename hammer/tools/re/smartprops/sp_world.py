"""sp_world.py -- smartprops.dll 20261124 with tier0.dll 20261124 under unicorn, for whole evaluations (slot 17
0x18001f960) of real compiled vsmarts. Used by sp_e2e.py.

* smartprops is mapped at its base, tier0 relocated to TIER0; smartprops' tier0 imports point at the real tier0
  exports (CBufferString, CUtlBuffer, LoadKV3, CUniformRandomStream, V_stricmp_fast ...).
* g_pMemAlloc (tier0's variable) points at a Python allocator; the libm entries (V_sincosf's sinf / cosf, V_atan2f,
  V_powf ...) answer from the repo's TS ports (FMA paths, what runs on the user's CPU) through sp_math_server.mjs:
  unicorn has no FMA, and tier0's flag-0 SSE2 path is not what runs in Hammer.
* the dll's C / C++ initializers run (0x1800d38b0 .. 0x1800d38d8, 0x1800d36b0 .. 0x1800d3898); thread-safe statics
  initialise once; the schema system (DAT_180166500) and the resource system (DAT_180166510) are Python objects.
* every dpps runs the CPU's way ((p0 + p1) + (p2 + p3), see sp_emu.py).

Anything unhandled (an import without a stub, a vfunc nobody wrote) raises with its name: nothing is answered by a
guess.
"""
import os
import struct
import subprocess
import sys

import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_INVALID
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9,
                               UC_X86_REG_RAX, UC_X86_REG_RIP, UC_X86_REG_GS_BASE)
import unicorn.x86_const as X86

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = r"D:/_cursor projects/cs2-hammer-browser"
BIN = os.path.join(MAIN, "tools/re/binaries")
SP_DLL = os.path.join(BIN, "smartprops_20261124.dll")
T0_DLL = os.path.join(BIN, "tier0_20261124.dll")
TIER0 = 0x2_8000_0000
STACK, STACK_SZ = 0x7000_0000, 0x200_0000
HEAP, HEAP_SZ = 0x10_0000_0000, 0x4000_0000
TRAP, TRAP_SZ = 0x7ffd_0000, 0x2_0000
DONE = 0x7fff_0000
TEB = 0x7400_0000_0000
XMM = [getattr(X86, "UC_X86_REG_XMM%d" % k) for k in range(16)]
ARGS = [UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9]
INIT_THREAD_HEADER, INIT_THREAD_FOOTER, ATEXIT = 0x1800ac044, 0x1800abfd8, 0x1800ac414


class Unhandled(Exception):
    pass


class MathServer:
    """sp_math_server.mjs: one line per call, '<name> <hex bits>...' -> '<hex bits>'."""

    def __init__(self):
        self.p = subprocess.Popen(["node", os.path.join(HERE, "sp_math_server.mjs")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True, bufsize=1)
        self.cache = {}

    def __call__(self, name, *bits):
        key = (name,) + bits
        r = self.cache.get(key)
        if r is None:
            self.p.stdin.write(" ".join([name] + ["%08x" % b for b in bits]) + "\n")
            line = self.p.stdout.readline().strip()
            if not line or line.startswith("!"):
                raise Unhandled("math %s: %s" % (name, line))
            r = self.cache[key] = int(line, 16)
        return r

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(10)
        except Exception:
            self.p.kill()


class World:
    def __init__(self):
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        self.math = MathServer()
        self.sp = pefile.PE(SP_DLL)
        self.t0 = pefile.PE(T0_DLL)
        self.t0.relocate_image(TIER0)
        for pe in (self.sp, self.t0):
            base = pe.OPTIONAL_HEADER.ImageBase
            img = pe.get_memory_mapped_image()
            u.mem_map(base, (len(img) + 0xfff) & ~0xfff)
            u.mem_write(base, img)
        for a, n in ((STACK, STACK_SZ), (HEAP, HEAP_SZ), (TRAP, TRAP_SZ), (DONE, 0x1000), (TEB, 0x10000)):
            u.mem_map(a, n)
        u.mem_write(TRAP, b"\xc3" * TRAP_SZ)
        u.mem_write(DONE, b"\xf4")
        self.brk = HEAP
        self.sizes = {}
        self.free_lists = {}
        self.traps = {}
        self.ntrap = 0
        # TEB: gs:[0x58] -> TLS slots; every module's tls index reads 0 here; the epoch at block + 0x10 is INT_MIN
        u.mem_write(TEB + 0x58, struct.pack("<Q", TEB + 0x1000))
        u.mem_write(TEB + 0x1000, struct.pack("<Q", TEB + 0x2000) * 64)
        u.mem_write(TEB + 0x2000, struct.pack("<i", -0x80000000) * 0x400)
        u.mem_write(TEB + 0x30, struct.pack("<Q", TEB))
        u.mem_write(TEB + 0x8, struct.pack("<QQ", STACK + STACK_SZ, STACK))
        u.reg_write(UC_X86_REG_GS_BASE, TEB)
        self.t0_exports = {e.name.decode(): TIER0 + e.address for e in self.t0.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
        # tier0's CRT is not started here; its strtod (the text KV3 reader) reads the current locale, which the CRT's
        # __acrt_initialize_locale (0x1802c85ec) points at the initial locale data: __acrt_current_locale_data (.bss
        # 0x1803aab10, read by construct_ptd 0x1802c99f0) = &__acrt_initial_locale_data (0x1803995d0)
        u.mem_write(TIER0 + 0x3aab10, struct.pack("<Q", TIER0 + 0x3995d0))
        self.error = None
        self.last_bad = None
        self._imports()
        self._dpps()
        self._fake_alloc()
        u.hook_add(UC_HOOK_CODE, self._on_trap, begin=TRAP, end=TRAP + TRAP_SZ - 1)
        self.hook(INIT_THREAD_HEADER, lambda w: (w.w32(w.arg(0), -1), w.ret()))
        self.hook(INIT_THREAD_FOOTER, lambda w: (w.w32(w.arg(0), -0x80000000), w.ret()))
        self.hook(ATEXIT, lambda w: w.ret(0))
        u.hook_add(UC_HOOK_MEM_INVALID, self._on_bad)

    # -- plumbing -------------------------------------------------------------------------------------------------
    def _on_bad(self, uc, access, addr, size, value, _):
        self.last_bad = (access, addr, uc.reg_read(UC_X86_REG_RIP))
        return False

    def trap(self, name, fn):
        a = TRAP + self.ntrap * 4
        self.ntrap += 1
        self.traps[a] = (name, fn)
        return a

    def _on_trap(self, uc, addr, size, _):
        name, fn = self.traps.get(addr, ("?", None))
        if fn is None:
            self.error = "no stub for %s (args %s, stack %s)" % (name, [hex(self.arg(i)) for i in range(4)], self.backtrace())
            uc.emu_stop()
            return
        try:
            fn(self)
        except Exception as ex:  # a stub that fails stops the run with its reason
            self.error = "%s: %r" % (name, ex)
            uc.emu_stop()

    def backtrace(self, n=12):
        """Code addresses found on the stack (a rough call chain, innermost first)."""
        sp = self.u.reg_read(UC_X86_REG_RSP)
        out = []
        for k in range(0, 0x4000, 8):
            v = self.q(sp + k)
            if 0x180001000 <= v < 0x1800d0000 or TIER0 + 0x1000 <= v < TIER0 + 0x330000:
                out.append(hex(v))
                if len(out) >= n:
                    break
        return out

    def hook(self, addr, fn):
        """Replace the function at addr (fn ends with w.ret())."""
        def h(uc, a, s, _):
            try:
                fn(self)
            except Exception as ex:
                self.error = "hook %x: %r" % (addr, ex)
                uc.emu_stop()
        self.u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)

    def arg(self, i):
        if i < 4:
            return self.u.reg_read(ARGS[i])
        return self.q(self.u.reg_read(UC_X86_REG_RSP) + 8 + 8 * i)

    def xmm_bits(self, i):
        return self.u.reg_read(XMM[i]) & 0xffffffff

    def set_xmm_bits(self, i, b):
        self.u.reg_write(XMM[i], b & 0xffffffff)

    def ret(self, rax=None):
        """Return from a hooked function (a trap's own `ret` byte returns for it)."""
        u = self.u
        if rax is not None:
            u.reg_write(UC_X86_REG_RAX, rax & 0xffffffffffffffff)
        rip = u.reg_read(UC_X86_REG_RIP)
        if TRAP <= rip < TRAP + TRAP_SZ:
            return
        sp = u.reg_read(UC_X86_REG_RSP)
        u.reg_write(UC_X86_REG_RIP, self.q(sp))
        u.reg_write(UC_X86_REG_RSP, sp + 8)

    def q(self, a):
        return struct.unpack("<Q", bytes(self.u.mem_read(a, 8)))[0]

    def d(self, a):
        return struct.unpack("<I", bytes(self.u.mem_read(a, 4)))[0]

    def i32(self, a):
        return struct.unpack("<i", bytes(self.u.mem_read(a, 4)))[0]

    def f32(self, a, n=1):
        v = struct.unpack("<%df" % n, bytes(self.u.mem_read(a, 4 * n)))
        return v[0] if n == 1 else list(v)

    def w64(self, a, v):
        self.u.mem_write(a, struct.pack("<Q", v & 0xffffffffffffffff))

    def w32(self, a, v):
        self.u.mem_write(a, struct.pack("<I", v & 0xffffffff))

    def cstr(self, a, n=4096):
        if not a:
            return None
        out = b""
        while True:
            chunk = bytes(self.u.mem_read(a + len(out), 256))
            k = chunk.find(b"\0")
            if k >= 0:
                return (out + chunk[:k]).decode("utf-8", "replace")
            out += chunk
            if len(out) > n:
                return out.decode("utf-8", "replace")

    def alloc(self, n, data=b""):
        n = (max(n, 16) + 15) & ~15
        bucket = self.free_lists.get(n)
        if bucket:
            p = bucket.pop()
            self.u.mem_write(p, data + b"\0" * (n - len(data)))
            self.sizes[p] = n
            return p
        p = (self.brk + 15) & ~15
        self.brk = p + n
        if self.brk > HEAP + HEAP_SZ:
            raise Unhandled("heap exhausted")
        self.u.mem_write(p, data + b"\0" * (n - len(data)))
        self.sizes[p] = n
        return p

    def string(self, s):
        b = s.encode()
        return self.alloc(len(b) + 1, b + b"\0")

    def bufstr(self, a):
        """A CBufferString's text: +0 u32 length (low 30 bits), +4 u32 capacity | flags (bit 30: inline at +8)."""
        n, c = struct.unpack("<II", bytes(self.u.mem_read(a, 8)))
        if (n & 0x3fffffff) == 0:
            return ""
        p = a + 8 if (c >> 30) & 1 else self.q(a + 8)
        return bytes(self.u.mem_read(p, n & 0x3fffffff)).decode("utf-8", "replace")

    def obj(self, name, slots, size=0x40):
        """An object whose vtable slots (index -> fn(w)) are Python; other slots stop the run with their name."""
        vt = self.alloc(8 * 128)
        for k in range(128):
            self.w64(vt + 8 * k, self.trap("%s vf%d (+0x%x)" % (name, k, 8 * k), slots.get(k)))
        o = self.alloc(size)
        self.w64(o, vt)
        return o

    # -- imports ------------------------------------------------------------------------------------------------
    def _imports(self):
        t0 = self.t0_exports
        for pe in (self.sp, self.t0):
            for d in pe.DIRECTORY_ENTRY_IMPORT:
                dll = d.dll.decode()
                for imp in d.imports:
                    name = imp.name.decode() if imp.name else "#%d" % imp.ordinal
                    if dll.lower() == "tier0.dll" and name in t0 and name not in MATH_STUBS and name not in TIER0_STUBS:
                        tgt = t0[name]
                    else:
                        tgt = self.trap(dll + "!" + name, MATH_STUBS.get(name) or TIER0_STUBS.get(name) or KERNEL_STUBS.get(name))
                    self.u.mem_write(imp.address, struct.pack("<Q", tgt))
        for rva, fn in TIER0_INTERNAL.values():
            self.hook(TIER0 + rva, fn)

    def _fake_alloc(self):
        def alloc(w):
            w.u.reg_write(UC_X86_REG_RAX, w.alloc(w.arg(1)))

        def realloc(w):
            p, n = w.arg(1), w.arg(2)
            q = w.alloc(n)
            if p:
                old = w.sizes.pop(p, None)
                w.u.mem_write(q, bytes(w.u.mem_read(p, min(old or n, n))))
                if old is not None:
                    w.free_lists.setdefault(old, []).append(p)
            w.u.reg_write(UC_X86_REG_RAX, q)

        def alloc_tagged(w):  # vf13 (+0x68): (tag byte, size), tier0 0x18021be9d
            w.u.reg_write(UC_X86_REG_RAX, w.alloc(w.arg(2)))

        def free(w, k=1):
            p = w.arg(k)
            n = w.sizes.pop(p, None)
            if n is not None:
                w.free_lists.setdefault(n, []).append(p)
            w.u.reg_write(UC_X86_REG_RAX, 0)

        def size(w):
            w.u.reg_write(UC_X86_REG_RAX, w.sizes.get(w.arg(1), 0))
        # vf14 (+0x70) FreeTagged(tag, p) tier0 0x18021ba7f; vf17 (+0x88) GetSize tier0 0x180198b04
        o = self.obj("IMemAlloc", {1: alloc, 2: realloc, 3: free, 13: alloc_tagged, 14: lambda w: free(w, 2), 17: size})
        self.w64(self.t0_exports["g_pMemAlloc"], o)

    def _dpps(self):
        import capstone
        from capstone import x86_const as CX
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        regmap = {getattr(CX, "X86_REG_XMM%d" % k): XMM[k] for k in range(16)}
        for pe in (self.sp, self.t0):
            base = pe.OPTIONAL_HEADER.ImageBase
            for sc in pe.sections:
                if not sc.Name.startswith(b".text"):
                    continue
                data, va = sc.get_data(), base + sc.VirtualAddress
                at = 0
                while at < len(data):
                    n = 0
                    for i in md.disasm(data[at:], va + at):
                        n = i.address + i.size - va
                        if i.mnemonic == "dpps":
                            ops = i.operands
                            if ops[1].type != CX.X86_OP_REG:
                                raise Unhandled("dpps with a memory operand at %x" % i.address)
                            self._dpps_hook(i.address, i.size, regmap[ops[0].reg], regmap[ops[1].reg], ops[2].imm)
                    at = max(n, at + 1)

    def _dpps_hook(self, at, size, rd, rs, imm):
        def f32(x):
            return struct.unpack("<f", struct.pack("<f", x))[0]

        def h(uc, addr, s, _):
            a = struct.unpack("<4f", uc.reg_read(rd).to_bytes(16, "little"))
            b = struct.unpack("<4f", uc.reg_read(rs).to_bytes(16, "little"))
            p = [f32(a[k] * b[k]) if (imm >> (4 + k)) & 1 else 0.0 for k in range(4)]
            r = f32(f32(p[0] + p[1]) + f32(p[2] + p[3]))
            out = [r if (imm >> k) & 1 else 0.0 for k in range(4)]
            uc.reg_write(rd, int.from_bytes(struct.pack("<4f", *out), "little"))
            uc.reg_write(UC_X86_REG_RIP, addr + size)
        self.u.hook_add(UC_HOOK_CODE, h, begin=at, end=at)

    # -- calls --------------------------------------------------------------------------------------------------
    def call(self, fn, *args, xmm=None, count=2_000_000_000):
        u = self.u
        sp = ((STACK + STACK_SZ - 0x10000) & ~0xf) - 8
        u.mem_write(sp, struct.pack("<Q", DONE))
        for k, a in enumerate(args):
            if k < 4:
                u.reg_write(ARGS[k], a & 0xffffffffffffffff)
            else:
                u.mem_write(sp + 8 + 8 * k, struct.pack("<Q", a & 0xffffffffffffffff))
        for i, b in (xmm or {}).items():
            u.reg_write(XMM[i], b)
        u.reg_write(UC_X86_REG_RSP, sp)
        self.error = None
        try:
            u.emu_start(fn, DONE, count=count)
        except Exception as ex:
            rip = u.reg_read(UC_X86_REG_RIP)
            raise Unhandled("%s at %x (bad access %s)" % (ex, rip, self.last_bad and tuple(hex(x) for x in self.last_bad)))
        if self.error:
            raise Unhandled(self.error)
        if u.reg_read(UC_X86_REG_RIP) != DONE:
            raise Unhandled("stopped at %x" % u.reg_read(UC_X86_REG_RIP))
        return u.reg_read(UC_X86_REG_RAX)

    def init(self):
        """The dll's C++ initializers (_initterm 0x1800d36b0 .. 0x1800d3898) except INIT_SKIP; the C ones
        (_initterm_e 0x1800d38b0 .. : CRT kernel32 lookups, __acrt_initialize_stdio, FLS) set up only the CRT."""
        for a in range(0x1800d36b0, 0x1800d3898, 8):
            f = self.q(a)
            if f and f not in INIT_SKIP:
                self.call(f)
        # the ConVar smartprop_print_timings (0x180168040, registered by the skipped 0x180001020 with value 0): its
        # value block (+8) is read as a byte at +0x58 after each evaluation (0x18000ed33)
        self.w64(0x180168048, self.alloc(0x80))


# initializers that touch only the host process: 0x180001220 tier0 memory / invalid-parameter handler setup,
# 0x180001290 the SSE2 check (writes 0x180150000, which nothing else reads), 0x180001020 the ConVar
# "smartprop_print_timings"
INIT_SKIP = {0x180001220, 0x180001290, 0x180001020}


def _internal(which):
    def fn(w):
        w.set_xmm_bits(0, w.math(which, w.xmm_bits(0)))
        w.ret()
    return fn


def _math1(name):
    return lambda w: w.set_xmm_bits(0, w.math(name, w.xmm_bits(0)))


def _math2(name):
    return lambda w: w.set_xmm_bits(0, w.math(name, w.xmm_bits(0), w.xmm_bits(1)))


def _sincosf(w):
    x = w.xmm_bits(0)
    w.w32(w.arg(1), w.math("sinf", x))
    w.w32(w.arg(2), w.math("cosf", x))


# tier0 V_* libm exports answered by the TS ports (sp_math_server.mjs names the port of each)
MATH_STUBS = {
    "V_sincosf": _sincosf,
    "V_sinf": _math1("sinf"), "V_cosf": _math1("cosf"), "V_tanf": _math1("tanf"),
    "V_asinf": _math1("asinf"), "V_acosf": _math1("acosf"), "V_atanf": _math1("atanf"), "V_atan2f": _math2("atan2f"),
    "V_expf": _math1("expf"), "V_exp2f": _math1("exp2f"), "V_logf": _math1("logf"), "V_log2f": _math1("log2f"),
    "V_log10f": _math1("log10f"), "V_powf": _math2("powf"), "V_fmodf": _math2("fmodf"), "V_roundf": _math1("roundf"),
    "V_sinhf": _math1("sinhf"), "V_coshf": _math1("coshf"), "V_tanhf": _math1("tanhf"),
}
# tier0's sinf / cosf (20261124, reached through its own exports)
TIER0_INTERNAL = {"sinf": (0x2e66a0, _internal("sinf")), "cosf": (0x2e0ea0, _internal("cosf"))}


def _rax(v):
    return lambda w: w.u.reg_write(UC_X86_REG_RAX, v)


TIER0_STUBS = {
    "Plat_IsInDebugSession": _rax(0), "Msg": _rax(0), "Warning": _rax(0), "Plat_NonFatalErrorFunc": _rax(0),
    "LoggingSystem_RegisterLoggingChannel": _rax(0), "Plat_RegisterModule": _rax(0), "DebugPrintKV3": _rax(0),
}
def _fls(w):
    if getattr(w, "_fls_slots", None) is None:
        w._fls_slots = {}
    return w._fls_slots


def _fls_set(w):
    _fls(w)[w.arg(0)] = w.arg(1)
    w.u.reg_write(UC_X86_REG_RAX, 1)


def _write_q(v):
    def fn(w):
        w.w64(w.arg(0), v)
        w.u.reg_write(UC_X86_REG_RAX, 1)
    return fn


# Clock reads (only the time-seeded CUniformRandomStream default constructor reaches them; every stream the dll draws
# from is SetSeed before its first draw, which resets the whole state) answer fixed values.
KERNEL_STUBS = {
    "GetSystemTimeAsFileTime": _write_q(0x01db000000000000), "QueryPerformanceCounter": _write_q(1000000),
    "QueryPerformanceFrequency": _write_q(10000000),
    "EnterCriticalSection": _rax(0), "LeaveCriticalSection": _rax(0), "AcquireSRWLockExclusive": _rax(0),
    "ReleaseSRWLockExclusive": _rax(0), "AcquireSRWLockShared": _rax(0), "ReleaseSRWLockShared": _rax(0),
    "WakeAllConditionVariable": _rax(0), "GetCurrentThreadId": _rax(0x1234), "IsDebuggerPresent": _rax(0),
    # the text KV3 reader (LoadKV3 on a kv3_text case) reaches these around its number parsing
    "GetLastError": _rax(0), "SetLastError": _rax(0),
    # the CRT's per-thread data (errno / locale for strtod): fiber-local slots, which the CRT fills itself (HeapAlloc)
    "FlsGetValue": lambda w: w.u.reg_write(UC_X86_REG_RAX, _fls(w).get(w.arg(0), 0)), "FlsSetValue": _fls_set,
    "FlsAlloc": _rax(1),
    "HeapAlloc": lambda w: w.u.reg_write(UC_X86_REG_RAX, w.alloc(max(w.arg(2), 16))), "HeapFree": _rax(1),
    "GetProcessHeap": _rax(1),
}

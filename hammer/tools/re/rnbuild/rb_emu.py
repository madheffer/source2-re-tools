"""Run vphysics2.dll 20261124's shape builders (RnHullCreate, RnMeshCreate) in unicorn: the expected outputs of
web/src/lib/rnbuild.

vphysics2 is mapped at its image base, tier0_20261124.dll relocated to TIER0_BASE (the nav_emu.py pattern):
vphysics2's tier0 imports point at tier0's own code for the math / UtlVector sizing (V_frexpf, V_cosf, V_sinf,
UtlVectorMemory_CalcNewAllocationCount, ...); the allocator (g_pMemAlloc vtable, UtlVectorMemory_Alloc,
MemAlloc_AllocFunc / FreeFunc) is a bump heap where every block reserves 8x its size so a grow stays in place. Any
other import stops the run with its name. rsqrtps / rsqrtss are hooked to this PC's Zen 4 table (rn_emu.amd_rsqrt);
an rcp estimate raises; dpps is summed as the hardware does (rn_emu.Emu._dpps).

V_logf, V_tanf, V_powf, V_sinf and V_cosf go to tier0_20261124.dll loaded natively (ctypes): tier0's CRT picks its FMA3 path on a machine with
FMA3 (dispatch flag 0x1803ab28c, set by tier0's CRT start-up, which the emulator does not run), and unicorn has no FMA,
so the emulated tier0 would take the SSE2 path a real run never takes. The ports (crt-logf.ts, crt-tanf.ts, crt-powf.ts) are the
FMA3 paths.
"""
import ctypes, os, struct, sys
import pefile, capstone
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import *

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402

BIN = os.path.join(HERE, "..", "binaries")
if not os.path.exists(os.path.join(BIN, "vphysics2_20261124.dll")):
    BIN = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries"

TIER0_BASE = 0x2_0000_0000
STACK, STACK_SZ = 0x7000_0000, 0x40_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x4000_0000
STUBS = 0x7ff0_0000
DONE = 0x7fff_0000
TIER0_CODE = (b"V_frexpf", b"?BuildMidpoint@CVertexKDTree@@QEAAXPEBMHH@Z",
              b"?BuildMidpointFromVertexSubSet@CVertexKDTree@@QEAAXPEBMHPEBHH@Z",
              b"?FindVertsInBox@CVertexKDTree@@QEBAXAEAV?$CUtlVectorFixedGrowable@PEBM$0EA@H@@AEBV?$Vec3D@M@@1H@Z", b"V_cosf", b"V_sinf", b"V_sincosf", b"V_acosf", b"V_asinf", b"V_atan2f", b"V_atanf",
              b"V_powf", b"V_logf", b"V_expf", b"V_tanf", b"V_fmodf", b"UtlVectorMemory_CalcNewAllocationCount",
              # string compares (no allocation): the meshutils attribute lookups
              b"?V_stristr_fast@@YAPEBDPEBD0@Z", b"_V_strnicmp_fast", b"V_stricmp_fast", b"_V_strncmp",
              b"?V_strnlen@@YAHPEBDH@Z", b"?IsEqual_FastCaseInsensitive@CUtlString@@QEBA_NPEBD@Z",
              b"?IsEqual_CaseSensitive@CUtlString@@QEBA_NPEBD@Z")

f32, fbits, bitsf = rn_emu.f32, rn_emu.fbits, rn_emu.bitsf


def _load(name, base=None):
    pe = pefile.PE(os.path.join(BIN, name), fast_load=True)
    pe.parse_data_directories()
    if base is not None:
        pe.relocate_image(base)
    return pe


class RbEmu:
    def __init__(self):
        self.vp = _load("vphysics2_20261124.dll")
        self.t0 = _load("tier0_20261124.dll", TIER0_BASE)
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        self.imgs = []
        for pe in (self.vp, self.t0):
            img = pe.get_memory_mapped_image()
            base = pe.OPTIONAL_HEADER.ImageBase
            u.mem_map(base, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL)
            u.mem_write(base, img)
            self.imgs.append((base, img))
        u.mem_map(STACK, STACK_SZ)
        u.mem_map(HEAP, HEAP_SZ)
        u.mem_map(STUBS, 0x10000)
        u.mem_map(DONE, 0x1000)
        u.mem_write(DONE, b"\xf4")
        u.mem_write(STUBS, b"\xc3" * 0x10000)
        self.brk = HEAP
        self.warnings = []
        self.sizes, self.reserve = {}, {}
        self.n_stub = 0
        self.rsqrt = rn_emu.amd_rsqrt()
        self.dpps = True
        self._hook_estimates(self.vp)
        t0exp = {e.name: TIER0_BASE + e.address for e in self.t0.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
        native = self.native = ctypes.WinDLL(os.path.abspath(os.path.join(BIN, "tier0_20261124.dll")))
        hooks = {b"UtlVectorMemory_Alloc": self.utl_alloc, b"MemAlloc_AllocFunc": self.alloc_rcx,
                 b"MemAlloc_FreeFunc": self.free,
                 # the meshutils mesh 0x1803826d0 embeds a KeyValues at +0x165 (ctor / dtor only; a KeyValues method
                 # met in a run is still an unhandled import)
                 b"??0KeyValues@@QEAA@PEBDPEAVIKeyValuesSystem@@_N@Z": self.free, b"??1KeyValues@@QEAA@XZ": self.free,
                 # CUtlString is one char* (attribute names of the meshutils mesh)
                 b"?SetDirect@CUtlString@@QEAAXPEBDH@Z": self.str_set, b"?Purge@CUtlString@@QEAAXXZ": self.str_purge,
                 b"?FreeMemoryBlock@CUtlString@@AEAAXXZ": self.str_purge, b"?Set@CUtlString@@QEAAXPEBD@Z": self.str_set_c,
                 # the mesh name (CBufferString +0x130) the simplifier 0x1803b7d40 copies: names never reach geometry,
                 # so Insert / Purge leave it empty
                 b"?Insert@CBufferString@@QEAAPEBDHPEBDH_N@Z": self.bstr_insert,
                 b"?Purge@CBufferString@@QEAAXH@Z": self.free,
                 # SimplifyMesh 0x180386200 copies the mesh's KeyValues member (+0x165): metadata, never geometry
                 b"??4KeyValues@@QEAAAEAV0@AEBV0@@Z": lambda uc: self.ret(uc, uc.reg_read(UC_X86_REG_RCX)),
                 # RnMeshCreate's "SimplifyMesh (%.3f) (v=%d,t=%d) to (v=%d,t=%d)" console line
                 b"?DevMsg@@YAXPEBDZZ": self.free,
                 # the 'GEOV' debug buffer 0x180385600 that 0x180396330 builds and only fills for a debug convar: an
                 # empty buffer with its put-overflow bit (+0x19 bit 0) set, so every put (0x180385830) skips
                 b"??0CUtlBuffer@@QEAA@HHW4BufferFlags_t@0@@Z": self.buf_ctor,
                 b"AcquireSRWLockExclusive": self.free, b"ReleaseSRWLockExclusive": self.free,
                 b"SleepConditionVariableSRW": self.free, b"WakeAllConditionVariable": self.free,
                 # Warning(fmt, arg): recorded in self.warnings as (format, first argument's 8 bytes) (RnMeshCreate's
                 # "cannot create degenerate mesh", the hull build's extrusion and simplify messages)
                 b"Warning": self.warning,
                 b"V_logf": self.native_f1(native.V_logf), b"V_tanf": self.native_f1(native.V_tanf),
                 b"V_powf": self.native_f2(native.V_powf), b"V_sinf": self.native_f1(native.V_sinf),
                 b"V_cosf": self.native_f1(native.V_cosf)}
        # CommandLine(): the ConVar registration 0x18034f4d0 asks it once (vf +0x90, parameter hash 0xbc4f1a2) whether
        # to leave its convars visible; the answer only sets flag bits (0x100000002), never a value. An object whose
        # every method returns 0 (parameter absent)
        cvt = self.malloc(0x400)
        for k in range(0x80):
            u.mem_write(cvt + k * 8, struct.pack("<Q", self.stub(self.free)))
        self.cmdline = self.malloc(0x10)
        u.mem_write(self.cmdline, struct.pack("<Q", cvt))
        hooks[b"CommandLine"] = lambda uc: self.ret(uc, self.cmdline)
        vt = self.malloc(0x400)
        for k in range(0x80):
            # vf 4 / 6: AllocAligned(size, align) / FreeAligned (0x180057c90 / 0x180057cb0, the decimator's vectors)
            fn = {1: self.alloc_rdx, 2: self.realloc_rdx, 3: self.free, 4: self.alloc_rdx, 6: self.free,
                  17: self.size_rdx}.get(k)
            u.mem_write(vt + k * 8, struct.pack("<Q", self.stub(fn or self.unhandled("g_pMemAlloc vf %d" % k))))
        obj = self.malloc(0x10)
        u.mem_write(obj, struct.pack("<Q", vt))
        gvar = self.malloc(0x10)
        u.mem_write(gvar, struct.pack("<Q", obj))
        # tier0's own g_pMemAlloc (CVertexKDTree's node arrays) points at the same fake allocator
        u.mem_write(t0exp[b"g_pMemAlloc"], struct.pack("<Q", obj))
        for e in self.vp.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                if i.name == b"g_pMemAlloc":
                    tgt = gvar
                elif i.name in hooks:
                    tgt = self.stub(hooks[i.name])
                elif i.name and b"CUtlBuffer@@" in i.name:  # the rest of the debug buffer's methods
                    tgt = self.stub(self.free)
                elif b"tier0" in e.dll.lower() and i.name in TIER0_CODE:
                    tgt = t0exp[i.name]
                else:
                    tgt = self.stub(self.unhandled((e.dll + b"!" + (i.name or b"?")).decode()))
                u.mem_write(i.address, struct.pack("<Q", tgt))
        # fake TEB for thread-local statics (_Init_thread_header reads gs:[0x58][_tls_index]): one TLS block from the
        # image's template; the SRW locks / condition variable of the thread-safe static init are no-ops
        tls = self.vp.DIRECTORY_ENTRY_TLS.struct
        tmpl = self.read(tls.StartAddressOfRawData, tls.EndAddressOfRawData - tls.StartAddressOfRawData)
        block = self.put(tmpl + b"\0" * (tls.SizeOfZeroFill + 0x100))
        idx = self.u32(tls.AddressOfIndex)
        arr = self.put(b"\0" * 8 * (idx + 1))
        u.mem_write(arr + 8 * idx, struct.pack("<Q", block))
        teb = self.put(b"\0" * 0x1000)
        u.mem_write(teb + 0x30, struct.pack("<Q", teb))
        u.mem_write(teb + 0x58, struct.pack("<Q", arr))
        u.reg_write(UC_X86_REG_GS_BASE, teb)
        # the C++ static initializers (CRT table 0x1803cf8b8..0x1803cfd60, in order): e.g. 0x180006c70 sets the default
        # meshutils attribute (DAT_18055db68, "position"), 0x180006456 the qh empty bounds DAT_180559010. atexit
        # (0x1803553dc) is skipped; an initializer that meets an import outside the emulated set gets 0 from it and
        # one that faults is skipped (listed in self.init_failed)
        self.u.hook_add(UC_HOOK_CODE, lambda uc, a, n, d: self.ret(uc, 0), begin=0x1803553dc, end=0x1803553dc)
        self.init_mode, self.init_failed = True, []
        for a in range(0x1803cf8b8, 0x1803cfd60, 8):
            fn = self.u64(a)
            if fn:
                try:
                    self.call(fn, timeout_us=2_000_000)
                except Exception as ex:
                    self.init_failed.append((hex(fn), str(ex)[:80]))
        self.init_mode = False
        self.register_convars()
        self.heap0 = self.brk
        # reset() goes back to this state: images with the patched imports and the initializers' writes, and the heap
        # up to here (allocator tables, TEB, initializers' blocks)
        self.imgs = [(base, self.read(base, len(img))) for base, img in self.imgs]
        self.heap_img = self.read(HEAP, self.heap0 - HEAP)

    def register_convars(self):
        """ConVar_Register as the engine runs it when vphysics2 connects: the static initializers only queue each ConVar
        (0x18034f4d0: entries of 0xa0 bytes in blocks of 100 from DAT_180559ec8, count +0x00, next block +0x3e88; per
        entry the name +0x00, the 0x78-byte description +0x18 with its default value at +0x07 and its type at +0x60, the
        ConVar +0x90), its data pointer still on the type's zero-filled default block. Registration gives it storage
        holding the default value (read at data +0x58), so a convar reads its default here, as in Hammer."""
        self.convars = {}
        blk = self.u64(0x180559EC8)
        while blk:
            for i in range(self.i32(blk)):
                ent = blk + 8 + i * 0xA0
                name = self.read(self.u64(ent), 64).split(b"\0")[0].decode()
                obj, desc = self.u64(ent + 0x90), ent + 0x18
                data = self.malloc(0x80)
                self.u.mem_write(data, bytes(self.read(self.u64(obj + 8), 0x58)) + self.read(desc + 7, 8) + bytes(0x20))
                self.u.mem_write(obj + 8, struct.pack("<Q", data))
                self.convars[name] = (obj, data, struct.unpack("<h", self.read(desc + 0x60, 2))[0])
            blk = self.u64(blk + 0x3E88)

    # --- estimates (rn_emu's hooks, over vphysics2's .text) ---
    def _hook_estimates(self, pe):
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.skipdata = True
        md.detail = True
        base = pe.OPTIONAL_HEADER.ImageBase
        for s in pe.sections:
            if not s.Name.startswith(b".text"):
                continue
            for i in md.disasm(s.get_data(), base + s.VirtualAddress):
                if i.mnemonic == "dpps":
                    self.u.hook_add(UC_HOOK_CODE, lambda uc, a, n, d: rn_emu.Emu._dpps(self, uc, a, n, d),
                                    begin=i.address, end=i.address, user_data=i)
                if i.mnemonic in ("rsqrtps", "rsqrtss", "rcpps", "rcpss"):
                    self.u.hook_add(UC_HOOK_CODE, lambda uc, a, n, d: rn_emu.Emu._estimate(self, uc, a, n, d),
                                    begin=i.address, end=i.address, user_data=(i.mnemonic, i.op_str, i.size))

    # --- stubs and heap ---
    def stub(self, fn):
        a = STUBS + self.n_stub * 16
        self.n_stub += 1
        self.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, data: fn(uc), begin=a, end=a)
        return a

    def native_f1(self, fn):
        """float(float) import run natively: xmm0 in, xmm0 out."""
        fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]

        def f(uc):
            x = bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff)
            uc.reg_write(UC_X86_REG_XMM0, fbits(fn(x)))
            self.ret(uc, 0)
            return
        return f

    def native_f2(self, fn):
        """float(float, float) import run natively: xmm0, xmm1 in, xmm0 out."""
        fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]

        def f(uc):
            x = bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff)
            y = bitsf(uc.reg_read(UC_X86_REG_XMM1) & 0xffffffff)
            uc.reg_write(UC_X86_REG_XMM0, fbits(fn(x, y)))
            self.ret(uc, 0)
            return
        return f

    def call_native_tanf(self, x):
        """tier0 V_tanf run natively (the value the hooked import gives)."""
        fn = self.native.V_tanf
        fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]
        return fn(x)

    def unhandled(self, name):
        def f(uc):
            if self.init_mode:
                self.ret(uc, 0)
                return
            raise RuntimeError("unhandled import " + name)
        return f

    def ret(self, uc, rax):
        sp = uc.reg_read(UC_X86_REG_RSP)
        rip = struct.unpack("<Q", uc.mem_read(sp, 8))[0]
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RAX, rax)
        uc.reg_write(UC_X86_REG_RIP, rip)

    def malloc(self, n, align=16):
        p = (self.brk + align - 1) & ~(align - 1)
        r = max(n * 8, 0x100)
        self.brk = p + r
        assert self.brk < HEAP + HEAP_SZ, "emu heap exhausted"
        self.sizes[p] = n
        self.reserve[p] = r
        return p

    def grow(self, old, n):
        if old and n <= self.reserve.get(old, 0):
            self.sizes[old] = n
            return old
        p = self.malloc(n)
        if old:
            self.u.mem_write(p, bytes(self.u.mem_read(old, min(n, self.sizes.get(old, 0)))))
        return p

    def alloc_rcx(self, uc):
        self.ret(uc, self.malloc(uc.reg_read(UC_X86_REG_RCX)))

    def alloc_rdx(self, uc):
        self.ret(uc, self.malloc(uc.reg_read(UC_X86_REG_RDX)))

    def realloc_rdx(self, uc):
        self.ret(uc, self.grow(uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)))

    def size_rdx(self, uc):
        self.ret(uc, self.sizes.get(uc.reg_read(UC_X86_REG_RDX), 0))

    def free(self, uc):
        self.ret(uc, 0)

    def warning(self, uc):
        fmt = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RCX), 256)).split(b"\0")[0].decode("latin-1")
        self.warnings.append((fmt, uc.reg_read(UC_X86_REG_RDX)))
        self.ret(uc, 0)

    def cstr(self, p):
        return bytes(self.u.mem_read(p, 256)).split(b"\0")[0].decode("latin-1") if p else None

    def str_set(self, uc):  # CUtlString::SetDirect(this, const char *, int len)
        this, src, n = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8))
        n &= 0xffffffff
        p = self.malloc(n + 1)
        uc.mem_write(p, bytes(uc.mem_read(src, n)) + b"\0")
        uc.mem_write(this, struct.pack("<Q", p))
        self.ret(uc, 0)

    def str_set_c(self, uc):  # CUtlString::Set(this, const char *)
        this, src = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX)
        raw = bytes(uc.mem_read(src, 256)).split(b"\0")[0] if src else b""
        p = self.malloc(len(raw) + 1)
        uc.mem_write(p, raw + b"\0")
        uc.mem_write(this, struct.pack("<Q", p))
        self.ret(uc, 0)

    def buf_ctor(self, uc):
        this = uc.reg_read(UC_X86_REG_RCX)  # tier0 20261124 0x180198610 writes 0x40 bytes (+0x38 last)
        uc.mem_write(this, b"\0" * 0x40)
        uc.mem_write(this + 0x19, bytes([uc.reg_read(UC_X86_REG_R9) & 0xff]))  # the flags argument
        self.ret(uc, this)

    def bstr_insert(self, uc):
        self.ret(uc, uc.reg_read(UC_X86_REG_RCX) + 8)

    def str_purge(self, uc):
        uc.mem_write(uc.reg_read(UC_X86_REG_RCX), struct.pack("<Q", 0))
        self.ret(uc, 0)

    def utl_alloc(self, uc):
        old, re, n, on = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        if (re & 0xff) and old:
            self.ret(uc, self.grow(old, n))
            return
        p = self.malloc(n)
        if old and on:
            uc.mem_write(p, bytes(uc.mem_read(old, min(n, on))))
        self.ret(uc, p)

    def reset(self):
        """Fresh images and heap for the next case (hooks and the fake allocator stay)."""
        for base, img in self.imgs:
            self.u.mem_write(base, img)
        self.u.mem_write(HEAP, self.heap_img)
        self.brk = self.heap0
        self.sizes = {k: v for k, v in self.sizes.items() if k < self.heap0}
        self.warnings = []

    # --- calls ---
    def call(self, fn, *args, timeout_us=0):
        """fn(args...) Win64: ints, ('f', x) floats or ('d', x) doubles; first four in rcx.. / xmm0.., the rest on the stack."""
        u = self.u
        sp = STACK + STACK_SZ - 0x2000
        rest = args[4:]
        sp -= 0x20 + 8 * len(rest)
        sp &= ~0xf
        for k, a in enumerate(rest):
            u.mem_write(sp + 0x20 + 8 * k, self._bits(a))
        sp -= 8
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.reg_write(UC_X86_REG_RSP, sp)
        ir = (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)
        xr = (UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)
        for k, a in enumerate(args[:4]):
            v = struct.unpack("<Q", self._bits(a))[0]
            u.reg_write(xr[k] if isinstance(a, tuple) else ir[k], v)
        try:
            u.emu_start(fn, DONE, timeout=timeout_us)
        except Exception as ex:
            rip = u.reg_read(UC_X86_REG_RIP)
            top = struct.unpack("<Q", u.mem_read(u.reg_read(UC_X86_REG_RSP), 8))[0]
            raise RuntimeError("emu stop at rip=%x [rsp]=%x: %s" % (rip, top, ex))
        return u.reg_read(UC_X86_REG_RAX)

    @staticmethod
    def _bits(a):
        if isinstance(a, tuple):
            return struct.pack("<d", a[1]) if a[0] == "d" else struct.pack("<f", a[1]) + b"\0" * 4
        return struct.pack("<Q", a & 0xffffffffffffffff)

    def put(self, data):
        p = self.malloc(len(data))
        self.u.mem_write(p, bytes(data))
        return p

    def putf(self, vals):
        return self.put(struct.pack("<%df" % len(vals), *vals))

    def read(self, p, n):
        return bytes(self.u.mem_read(p, n))

    def u8(self, p): return self.read(p, 1)[0]
    def u16(self, p): return struct.unpack("<H", self.read(p, 2))[0]
    def i32(self, p): return struct.unpack("<i", self.read(p, 4))[0]
    def u32(self, p): return struct.unpack("<I", self.read(p, 4))[0]
    def u64(self, p): return struct.unpack("<Q", self.read(p, 8))[0]
    def f(self, p): return struct.unpack("<f", self.read(p, 4))[0]
    def fs(self, p, n): return list(struct.unpack("<%df" % n, self.read(p, 4 * n)))

"""Run vphysics2.dll 20261124's own query code in unicorn (the expected outputs of the lib/navgen/rn-query ports).

Emu(dll) maps the image, a stack and a bump heap. call(fn, args, stack=[...], xmm={i: float}) runs fn with the Win64
convention (rcx, rdx, r8, r9, then stack slots from [rsp+0x28]); floats in the first four slots go in xmm0..3.
Allocator imports are not used by the query code; a fetch outside the image stops with the address.
rsqrtps / rcpps / rsqrtss / rcpss are hooked to the AMD Zen 4 table of web/src/lib/tier0/rsqrtps.ts (rsqrt only; an
rcp met in a run raises, so no result silently takes unicorn's own estimate).
Emu(dpps=True) also hooks every dpps: unicorn (QEMU 5) adds the four products in sequence, the hardware as
(p0 + p1) + (p2 + p3) (Intel SDM DPPS); the hook does the hardware's sum. Off by default so the vectors made before
it (whose cases met no dpps where the two differ) stay as they were.
"""
import os, struct
import pefile, capstone
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL, UC_HOOK_MEM_INVALID
from unicorn.x86_const import *

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
if not os.path.exists(os.path.join(BIN, "vphysics2_20261124.dll")):
    BIN = r"D:\_cursor projects\cs2-hammer-browser\tools\re\binaries"

STACK, STACK_SZ = 0x7000_0000, 0x40_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x1000_0000
DONE = 0x7fff_0000

f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
fbits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
bitsf = lambda u: struct.unpack("<f", struct.pack("<I", u & 0xffffffff))[0]


XMM = {"xmm%d" % i: globals()["UC_X86_REG_XMM%d" % i] for i in range(16)}
_REG = {n: globals()["UC_X86_REG_" + n.upper()] for n in ("rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp", "r8",
                                                           "r9", "r10", "r11", "r12", "r13", "r14", "r15")}


class Emu:
    def __init__(self, dll="vphysics2_20261124.dll", rsqrt=None, dpps=False):
        pe = self.pe = pefile.PE(os.path.join(BIN, dll), fast_load=True)
        self.base = pe.OPTIONAL_HEADER.ImageBase
        img = pe.get_memory_mapped_image()
        size = (len(img) + 0xfff) & ~0xfff
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        u.mem_map(self.base, size, UC_PROT_ALL)
        u.mem_write(self.base, img)
        self.img = img
        u.mem_map(STACK, STACK_SZ)
        u.mem_map(HEAP, HEAP_SZ)
        u.mem_map(DONE, 0x1000)
        u.mem_write(DONE, b"\xf4")
        self.brk = HEAP
        self.rsqrt = rsqrt  # callable(float32 bits) -> float32 bits, or None to raise on rsqrt
        self.text = (self.base, self.base + size)
        self.dpps = dpps
        self.rcp = None  # callable(address, float32 bits) -> float32 bits, or None to raise on rcp
        self._hook_estimates()

    def _hook_estimates(self):
        """Find every rsqrtps / rsqrtss / rcpps / rcpss in .text and hook it."""
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.skipdata = True
        md.detail = True
        for s in self.pe.sections:
            if not s.Name.startswith(b".text"):
                continue
            a = self.base + s.VirtualAddress
            data = s.get_data()
            for i in md.disasm(data, a):
                if i.mnemonic == "dpps" and self.dpps:
                    self.u.hook_add(UC_HOOK_CODE, self._dpps, begin=i.address, end=i.address, user_data=i)
                if i.mnemonic in ("rsqrtps", "rsqrtss", "rcpps", "rcpss"):
                    self.u.hook_add(UC_HOOK_CODE, self._estimate, begin=i.address, end=i.address,
                                    user_data=(i.mnemonic, i.op_str, i.size))

    def _estimate(self, uc, addr, size, data):
        mn, ops, sz = data
        rcp = mn.startswith("rcp")
        est = (lambda x: self.rcp(addr, x)) if rcp and self.rcp else None if rcp else self.rsqrt
        if est is None:
            raise RuntimeError("estimate %s %s at %x not modelled" % (mn, ops, addr))
        dst, src = [o.strip() for o in ops.split(",", 1)]
        regs = XMM
        if src in regs:
            v = uc.reg_read(regs[src])
        else:
            raise RuntimeError("memory operand %s at %x" % (src, addr))
        lanes = [(v >> (32 * k)) & 0xffffffff for k in range(4)]
        old = uc.reg_read(regs[dst])
        if mn in ("rsqrtps", "rcpps"):
            out = [est(x) for x in lanes]
        else:
            out = [est(lanes[0])] + [(old >> (32 * k)) & 0xffffffff for k in range(1, 4)]
        uc.reg_write(regs[dst], sum(o << (32 * k) for k, o in enumerate(out)))
        uc.reg_write(UC_X86_REG_RIP, addr + sz)

    def _dpps(self, uc, addr, size, i):
        """dpps dst, src, imm: products of the lanes imm bits 4..7 select, (t0 + t1) + (t2 + t3), written to the lanes
        imm bits 0..3 select (others 0)."""
        from capstone.x86 import X86_OP_REG, X86_OP_MEM, X86_OP_IMM
        ops = i.operands
        dst = i.reg_name(ops[0].reg)
        a = uc.reg_read(XMM[dst])
        if ops[1].type == X86_OP_REG:
            b = uc.reg_read(XMM[i.reg_name(ops[1].reg)])
        else:
            m = ops[1].mem
            ea = m.disp
            if m.base:
                ea += uc.reg_read(_REG[i.reg_name(m.base)]) if i.reg_name(m.base) != "rip" else addr + size
            if m.index:
                ea += uc.reg_read(_REG[i.reg_name(m.index)]) * m.scale
            b = int.from_bytes(bytes(uc.mem_read(ea & 0xffffffffffffffff, 16)), "little")
        imm = ops[2].imm
        la = [bitsf((a >> (32 * k)) & 0xffffffff) for k in range(4)]
        lb = [bitsf((b >> (32 * k)) & 0xffffffff) for k in range(4)]
        t = [f32(la[k] * lb[k]) if imm & (0x10 << k) else 0.0 for k in range(4)]
        r = f32(f32(t[0] + t[1]) + f32(t[2] + t[3]))
        out = sum((fbits(r) if imm & (1 << k) else 0) << (32 * k) for k in range(4))
        uc.reg_write(XMM[dst], out)
        uc.reg_write(UC_X86_REG_RIP, addr + size)

    def reset(self):
        """A fresh image and heap for the next case (the hooks stay)."""
        self.u.mem_write(self.base, self.img)
        self.brk = HEAP

    def malloc(self, n, align=16):
        p = (self.brk + align - 1) & ~(align - 1)
        self.brk = p + max(n, 16)
        assert self.brk < HEAP + HEAP_SZ
        return p

    def put(self, data, align=16):
        p = self.malloc(len(data), align)
        self.u.mem_write(p, bytes(data))
        return p

    def putf(self, *vals):
        return self.put(struct.pack("<%df" % len(vals), *vals))

    def read(self, p, n):
        return bytes(self.u.mem_read(p, n))

    def readf(self, p, n):
        return list(struct.unpack("<%df" % n, self.read(p, 4 * n)))

    def call(self, fn, args=(), stack=(), xmm=None):
        """args: up to 4 ints (pointers); stack: further slots (int, or ('f', float)); xmm: {index: float}."""
        u = self.u
        nslots = max(4 + len(stack), 4)
        sp = (STACK + STACK_SZ - 0x10000) & ~0xf
        sp -= 8 * nslots
        for k, s in enumerate(stack):
            v = fbits(s[1]) if isinstance(s, tuple) else s
            u.mem_write(sp + 0x20 + 8 * k, struct.pack("<Q", v & 0xffffffffffffffff))
        sp -= 8
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.reg_write(UC_X86_REG_RSP, sp)
        for r, v in zip((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), args):
            u.reg_write(r, v)
        for i, v in (xmm or {}).items():
            u.reg_write(XMM["xmm%d" % i], fbits(v))
        try:
            u.emu_start(fn, DONE)
        except Exception as e:
            raise RuntimeError("%s at rip %x" % (e, u.reg_read(UC_X86_REG_RIP)))
        return u.reg_read(UC_X86_REG_RAX)

    def xmm0f(self):
        return bitsf(self.u.reg_read(UC_X86_REG_XMM0) & 0xffffffff)


def amd_rsqrt():
    """rsqrtps of one lane (float32 bits -> bits) from the table in web/src/lib/tier0/rsqrtps.ts (AMD Zen 4)."""
    import base64, re as _re
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "tier0",
                            "rsqrtps.ts")).read()
    enc = "".join(_re.findall(r"^\s+'([A-Za-z0-9+/=]+)',?$", src, _re.M))
    raw = base64.b64decode(enc)
    m = [0] * 8192
    v = 4095
    for k in range(8192):
        i = 4096 + k if k < 4096 else k - 4096
        if k > 0:
            v -= (raw[(k - 1) >> 2] >> (2 * ((k - 1) & 3))) & 3
        m[i] = v

    def rs(b):
        e = (b >> 23) & 0xff
        if e == 0:
            return 0xff800000 if b >> 31 else 0x7f800000
        if b >> 31:
            return 0xffc00000
        if e == 0xff:
            return 0xffc00000 if b & 0x7fffff else 0
        k = (e - 127) >> 1
        return ((126 - k) << 23) | (m[((e & 1) << 12) | ((b >> 11) & 0xfff)] << 11)
    return rs

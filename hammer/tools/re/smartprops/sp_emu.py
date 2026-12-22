"""sp_emu.py -- run smartprops.dll 20261124 functions under unicorn (leaf math and small helpers), for the bit-exact
vector checks of web/src/lib/smartprops.

    from sp_emu import Emu
    e = Emu(); r = e.call(0x180077af0, xmm={0: [..4 floats..], 1: [...]}); r.xmm(0), r.xmm(1)

The image is mapped at its preferred base with the static initializers the checked functions read applied
(0x180001000: 0x1801680f0 = identity quaternion; 0x180001400: 0x180160030 / 0x180160040 = identity transform).
Imports trap: a checked function that calls one stops with its name. Heap / stack are plain mapped ranges;
`alloc(n)` returns zeroed memory for in/out structs.

    python sp_emu.py <cases.json> <out.json>     cases: [{"fn": "0x...", "xmm": {"0": [f,f,f,f]}, "regs": {"rcx": "mem:0"},
                                                          "mem": [[f, ...] floats per buffer], "out": [[buf, nfloats], ...]}]
"""
import json
import os
import struct
import sys

import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9,
                               UC_X86_REG_RAX, UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "..", "..", "binaries")
if not os.path.exists(os.path.join(BIN, "smartprops_20261124.dll")):
    BIN = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries"
STACK, STACK_SZ = 0x7000_0000, 0x10_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x100_0000
TRAP, DONE = 0x7ffd_0000, 0x7fff_0000
XMM = [UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3]
REGS = {"rcx": UC_X86_REG_RCX, "rdx": UC_X86_REG_RDX, "r8": UC_X86_REG_R8, "r9": UC_X86_REG_R9}


class Result:
    def __init__(self, emu):
        self.e = emu

    def xmm(self, i):
        v = self.e.u.reg_read(XMM[i])
        return list(struct.unpack("<4f", v.to_bytes(16, "little")))

    def xmm_bits(self, i):
        v = self.e.u.reg_read(XMM[i])
        return list(struct.unpack("<4I", v.to_bytes(16, "little")))

    def rax(self):
        return self.e.u.reg_read(UC_X86_REG_RAX)


class Emu:
    def __init__(self):
        pe = pefile.PE(os.path.join(BIN, "smartprops_20261124.dll"))
        base = pe.OPTIONAL_HEADER.ImageBase
        img = pe.get_memory_mapped_image()
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        u.mem_map(base, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL)
        u.mem_write(base, img)
        for a, n in ((STACK, STACK_SZ), (HEAP, HEAP_SZ), (TRAP, 0x10000), (DONE, 0x1000)):
            u.mem_map(a, n)
        u.mem_write(TRAP, b"\xf4" * 0x10000)
        u.mem_write(DONE, b"\xf4")
        self.traps = []
        for d in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in d.imports:
                u.mem_write(imp.address, struct.pack("<Q", TRAP + len(self.traps) * 4))
                self.traps.append(d.dll.decode() + "!" + (imp.name.decode() if imp.name else "#%d" % imp.ordinal))
        ident_q = bytes(u.mem_read(0x1801389d0, 16))
        u.mem_write(0x1801680f0, ident_q)
        u.mem_write(0x180160030, struct.pack("<4f", 0, 0, 0, 1))
        u.mem_write(0x180160040, ident_q)
        self.brk = HEAP
        self._hook_dpps(pe, base)

    def _hook_dpps(self, pe, base):
        """unicorn (QEMU 5) sums dpps sequentially, ((p0 + p1) + p2) + p3; the CPU (Intel SDM DPPS, AMD the same)
        adds pairwise, (p0 + p1) + (p2 + p3). Every dpps of the image runs the CPU's way here."""
        import capstone
        from capstone import x86_const as X
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        text = [sc for sc in pe.sections if sc.Name.startswith(b".text")][0]
        data, va = text.get_data(), base + text.VirtualAddress
        self.dpps = {}
        at = 0
        while at < len(data):
            n = 0
            for i in md.disasm(data[at:], va + at):
                n = i.address + i.size - va
                if i.mnemonic == "dpps":
                    ops = i.operands
                    self.dpps[i.address] = (i.size, ops[0].reg, ops[1].reg if ops[1].type == X.X86_OP_REG else None,
                                            ops[1].mem if ops[1].type == X.X86_OP_MEM else None, ops[2].imm, i)
            at = max(n, at + 1)
        regmap = {getattr(X, "X86_REG_XMM%d" % k): getattr(__import__("unicorn.x86_const", fromlist=["x"]), "UC_X86_REG_XMM%d" % k) for k in range(16)}

        def f32(x):
            return struct.unpack("<f", struct.pack("<f", x))[0]

        def hook(uc, addr, size, _):
            size, rd, rs, mem, imm, ins = self.dpps[addr]
            a = struct.unpack("<4f", uc.reg_read(regmap[rd]).to_bytes(16, "little"))
            if rs is not None:
                b = struct.unpack("<4f", uc.reg_read(regmap[rs]).to_bytes(16, "little"))
            else:
                raise RuntimeError("dpps with a memory operand at %x" % addr)
            p = [f32(a[k] * b[k]) if (imm >> (4 + k)) & 1 else 0.0 for k in range(4)]
            r = f32(f32(p[0] + p[1]) + f32(p[2] + p[3]))
            out = [r if (imm >> k) & 1 else 0.0 for k in range(4)]
            uc.reg_write(regmap[rd], int.from_bytes(struct.pack("<4f", *out), "little"))
            uc.reg_write(0x29, addr + size)  # UC_X86_REG_RIP
        for a in self.dpps:
            self.u.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)

    def alloc(self, n, data=b""):
        p = (self.brk + 15) & ~15
        self.brk = p + max(n, 16)
        self.u.mem_write(p, data + b"\0" * (max(n, 16) - len(data)))
        return p

    def floats(self, p, n):
        return list(struct.unpack("<%df" % n, bytes(self.u.mem_read(p, 4 * n))))

    def call(self, fn, xmm=None, regs=None, stack_args=()):
        u = self.u
        sp = STACK + STACK_SZ - 0x1000
        u.mem_write(sp, struct.pack("<Q", DONE))
        for k, a in enumerate(stack_args):
            u.mem_write(sp + 0x28 + 8 * k, struct.pack("<Q", a))
        u.reg_write(UC_X86_REG_RSP, sp)
        for i, v in (xmm or {}).items():
            raw = struct.pack("<4f", *v) if not isinstance(v, bytes) else v
            u.reg_write(XMM[int(i)], int.from_bytes(raw, "little"))
        for r, v in (regs or {}).items():
            u.reg_write(REGS[r], v)
        try:
            u.emu_start(fn, DONE, count=5_000_000)
        except Exception as ex:  # an import trap or a fault: report which
            rip = u.reg_read(0x29)  # UC_X86_REG_RIP
            if TRAP <= rip < TRAP + 0x10000:
                raise RuntimeError("import " + self.traps[(rip - TRAP) // 4])
            raise RuntimeError("%s at %x" % (ex, rip))
        return Result(self)


if __name__ == "__main__":
    print(Emu().call(0x180077af0, xmm={0: [1, 2, 3, 1], 1: [0, 0, 0, 1], 2: [4, 5, 6, 1], 3: [0, 0, 0, 1]}).xmm(0))

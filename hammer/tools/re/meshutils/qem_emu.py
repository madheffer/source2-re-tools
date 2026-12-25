"""Run hammer.dll 20261112's meshutils QEM simplifier (FUN_181376dc0 / FUN_18137b3a0 / FUN_181377f40) in unicorn.

    python qem_emu.py <cases.json> <out.json>   (cases from qem_cases1.py / qem_cases2.py; the merged
    cases + results are web/src/lib/meshutils/qem-simplify.vectors.json)
cases: [{"v": [x,y,z,...] (doubles), "t": [i,j,k,...], "e": error}]
out:   [{"v": [...], "t": [...]}]  (the simplified mesh as FUN_181377f40 leaves it)
Allocators (MemAlloc_AllocAlignedFunc 0x181376330 / Free 0x181376340, g_pMemAlloc Alloc 0x1803d42e0 /
Free 0x1802d6eb0) are hooked with a bump heap; everything else is the dll's own code.
"""
import json, os, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import *

DLL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries", "hammer_20261112.dll")
pe = pefile.PE(DLL, fast_load=True)
BASE = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
SIZE = (len(img) + 0xfff) & ~0xfff

STACK, STACK_SZ = 0x7000_0000, 0x40_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x4000_0000
DONE = 0x7fff_0000


class Emu:
    def __init__(self):
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        u.mem_map(BASE, SIZE, UC_PROT_ALL)
        u.mem_write(BASE, img)
        u.mem_map(STACK, STACK_SZ)
        u.mem_map(HEAP, HEAP_SZ)
        u.mem_map(DONE, 0x1000)
        u.mem_write(DONE, b"\xf4")
        self.brk = HEAP
        for a, f in ((0x181376330, self.alloc), (0x1803d42e0, self.alloc), (0x181376340, self.free), (0x1802d6eb0, self.free)):
            u.hook_add(UC_HOOK_CODE, f, begin=a, end=a)

    def ret(self, uc, rax):
        sp = uc.reg_read(UC_X86_REG_RSP)
        rip = struct.unpack("<Q", uc.mem_read(sp, 8))[0]
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RAX, rax)
        uc.reg_write(UC_X86_REG_RIP, rip)

    def malloc(self, n):
        p = (self.brk + 15) & ~15
        self.brk = p + max(n, 16)
        assert self.brk < HEAP + HEAP_SZ
        return p

    def alloc(self, uc, addr, size, data):
        self.ret(uc, self.malloc(uc.reg_read(UC_X86_REG_RCX)))

    def free(self, uc, addr, size, data):
        self.ret(uc, 0)

    def call(self, fn, rcx=0, rdx=0, r8=0, r9=0, xmm1=None):
        u = self.u
        sp = STACK + STACK_SZ - 0x1000
        sp -= 8
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.reg_write(UC_X86_REG_RSP, sp)
        for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)):
            u.reg_write(r, v)
        if xmm1 is not None:
            u.reg_write(UC_X86_REG_XMM1, struct.unpack("<Q", struct.pack("<d", xmm1))[0])
        u.emu_start(fn, DONE)

    def put(self, data):
        p = self.malloc(len(data))
        self.u.mem_write(p, data)
        return p


def run(case):
    e = Emu()
    v, t = case["v"], case["t"]
    nv, nt = len(v) // 3, len(t) // 3
    vp = e.put(struct.pack("<%dd" % len(v), *v)) if v else 0
    tp = e.put(struct.pack("<%di" % len(t), *t)) if t else 0
    mesh = e.put(struct.pack("<iiQiiQ", nv, 0, vp, nt, 0, tp))
    simp = e.put(b"\0" * 0x80)
    out = e.put(b"\0" * 0x20)
    e.call(0x181376dc0, simp, mesh)
    e.call(0x18137b3a0, simp, 0, 0xffffffff, xmm1=case["e"])
    e.call(0x181377f40, simp, out)
    onv, _, ovp, ont, _, otp = struct.unpack("<iiQiiQ", e.u.mem_read(out, 0x20))
    ov = list(struct.unpack("<%dd" % (onv * 3), e.u.mem_read(ovp, onv * 24))) if onv else []
    ot = list(struct.unpack("<%di" % (ont * 3), e.u.mem_read(otp, ont * 12))) if ont else []
    return {"v": ov, "t": ot}


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    res = [run(c) for c in cases]
    json.dump(res, open(sys.argv[2], "w"))
    for c, r in zip(cases, res):
        print(len(c["v"]) // 3, len(c["t"]) // 3, "->", len(r["v"]) // 3, len(r["t"]) // 3)

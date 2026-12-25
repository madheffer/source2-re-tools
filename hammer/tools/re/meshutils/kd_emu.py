"""Run tier0.dll 20261112's CVertexKDTree (BuildMidpoint 0x1801809b0, FindVertsInBox growable 0x18017f1e0) in unicorn.

    python kd_emu.py <cases.json> <out.json>
cases: [{"v": [x,y,z,...] (floats, stride 3), "q": [[minx,miny,minz,maxx,maxy,maxz], ...]}]
out:   [[[vertex numbers in the order FindVertsInBox returns them], ...], ...]
The tree is set up as hammer.dll's FUN_180b0c160 leaves it (block vector of 0x200: shift 9, mask 0x1ff).
g_pMemAlloc (0x1803ac458) points at a fake allocator: Alloc +8, Realloc +0x10, Free +0x18, GetSize +0x88.
"""
import json, os, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import *

DLL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries", "tier0_20261112.dll")
pe = pefile.PE(DLL, fast_load=True)
BASE = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
SIZE = (len(img) + 0xfff) & ~0xfff
G_PMEMALLOC = 0x1803ac458
STACK, STACK_SZ = 0x7000_0000, 0x40_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x1000_0000
STUB = 0x7ffe_0000
DONE = 0x7fff_0000


class Emu:
    def __init__(self):
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        u.mem_map(BASE, SIZE, UC_PROT_ALL)
        u.mem_write(BASE, img)
        u.mem_map(STACK, STACK_SZ)
        u.mem_map(HEAP, HEAP_SZ)
        u.mem_map(STUB, 0x1000)
        u.mem_write(STUB, b"\xc3" * 0x1000)
        u.mem_map(DONE, 0x1000)
        u.mem_write(DONE, b"\xf4")
        self.brk = HEAP
        self.sizes = {}
        vt = self.put(b"".join(struct.pack("<Q", STUB + k * 16) for k in range(64)))
        obj = self.put(struct.pack("<Q", vt))
        u.mem_write(G_PMEMALLOC, struct.pack("<Q", obj))
        u.hook_add(UC_HOOK_CODE, self.stub, begin=STUB, end=STUB + 0xfff)

    def malloc(self, n):
        p = (self.brk + 15) & ~15
        self.brk = p + max(n, 16)
        assert self.brk < HEAP + HEAP_SZ
        self.sizes[p] = n
        return p

    def put(self, data):
        p = self.malloc(len(data))
        self.u.mem_write(p, data)
        return p

    def stub(self, uc, addr, size, data):
        slot = (addr - STUB) // 16
        rdx, r8 = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)
        if slot == 1:
            r = self.malloc(rdx)
        elif slot == 2:
            r = self.malloc(r8)
            if rdx:
                old = self.sizes.get(rdx, 0)
                uc.mem_write(r, bytes(uc.mem_read(rdx, min(old, r8))))
        elif slot == 3:
            r = 0
        elif slot == 0x11:
            r = self.sizes.get(rdx, 0)
        else:
            raise RuntimeError("g_pMemAlloc slot 0x%x" % (slot * 8))
        uc.reg_write(UC_X86_REG_RAX, r)

    def call(self, fn, rcx=0, rdx=0, r8=0, r9=0, a5=None):
        u = self.u
        sp = STACK + STACK_SZ - 0x1000
        if a5 is not None:
            u.mem_write(sp + 0x20, struct.pack("<Q", a5))
        sp -= 8
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.reg_write(UC_X86_REG_RSP, sp)
        for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)):
            u.reg_write(r, v)
        u.emu_start(fn, DONE)


def run(case):
    e = Emu()
    v = case["v"]
    n = len(v) // 3
    vp = e.put(struct.pack("<%df" % len(v), *v))
    tree = e.put(b"\0" * 0x80)
    e.u.mem_write(tree + 0x20, struct.pack("<II", 9, 0x1ff))
    e.u.mem_write(tree + 0x38, struct.pack("<IBB", 0x200, 1, 1))
    e.call(0x1801809b0, tree, vp, n, 3)
    res = []
    for q in case["q"]:
        lo = e.put(struct.pack("<3f", *q[:3]))
        hi = e.put(struct.pack("<3f", *q[3:]))
        out = e.put(struct.pack("<iiQiI", 0, 0, 0, 0x40, 0x80000000) + b"\0" * (64 * 8))
        e.u.mem_write(out + 8, struct.pack("<Q", out + 0x18))
        e.call(0x18017f1e0, tree, out, lo, hi, 0)
        cnt, = struct.unpack("<i", e.u.mem_read(out, 4))
        mem, = struct.unpack("<Q", e.u.mem_read(out + 8, 8))
        ptrs = struct.unpack("<%dQ" % cnt, e.u.mem_read(mem, cnt * 8)) if cnt else []
        res.append([(p - vp) // 12 for p in ptrs])
    return res


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    json.dump([run(c) for c in cases], open(sys.argv[2], "w"))

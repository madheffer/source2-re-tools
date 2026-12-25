"""Run hammer.dll 20261112's FUN_180ab5440 body (mesh from a float soup, FUN_180c3ee00 weld at 1/32, FUN_180d3f6c0
simplify) in unicorn, with tier0.dll 20261112 relocated next to it for its imports.

    python weld_emu.py <cases.json> <out.json>
cases: [{"v": [x,y,z,...] (floats), "t": [i,j,k,...], "e": error (float)}]
out:   [{"wv": [...], "wt": [...], "v": [...], "t": [...]}]  welded mesh (after FUN_180c3ee00) and the result
Hammer's imports from tier0 resolve to tier0's exports; any other import stops the run with its name (the
KeyValues constructor of the mesh constructor FUN_180c3d8c0 returns at once).
tier0's g_pMemAlloc points at a fake allocator (Alloc +8, Realloc +0x10, Free +0x18, GetSize +0x88).
"""
import json, os, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import *

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
if not os.path.exists(os.path.join(BIN, "hammer_20261112.dll")):  # a worktree: the binaries are in the main checkout
    BIN = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries"
T0_BASE = 0x1_a000_0000
STACK, STACK_SZ = 0x7000_0000, 0x40_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x1000_0000
STUB, TRAP = 0x7ffe_0000, 0x7ffd_0000
DONE = 0x7fff_0000

hpe = pefile.PE(os.path.join(BIN, "hammer_20261112.dll"))
tpe = pefile.PE(os.path.join(BIN, "tier0_20261112.dll"))
tpe.relocate_image(T0_BASE)
T0_EXPORTS = {s.name.decode(): T0_BASE + s.address for s in tpe.DIRECTORY_ENTRY_EXPORT.symbols if s.name}
G_PMEMALLOC = T0_EXPORTS["g_pMemAlloc"]


class Emu:
    def __init__(self):
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        for pe, base in ((hpe, hpe.OPTIONAL_HEADER.ImageBase), (tpe, T0_BASE)):
            img = pe.get_memory_mapped_image()
            u.mem_map(base, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL)
            u.mem_write(base, img)
        u.mem_map(STACK, STACK_SZ)
        u.mem_map(HEAP, HEAP_SZ)
        u.mem_map(STUB, 0x1000)
        u.mem_write(STUB, b"\xc3" * 0x1000)
        u.mem_map(TRAP, 0x10000)
        u.mem_write(TRAP, b"\xf4" * 0x10000)
        u.mem_map(DONE, 0x1000)
        u.mem_write(DONE, b"\xf4")
        self.brk = HEAP
        self.sizes = {}
        self.traps = []
        for pe in (hpe, tpe):
            for d in pe.DIRECTORY_ENTRY_IMPORT:
                dll = d.dll.decode().lower()
                for imp in d.imports:
                    name = imp.name.decode() if imp.name else "#%d" % imp.ordinal
                    if pe is hpe and dll.startswith("tier0") and name in T0_EXPORTS:
                        a = T0_EXPORTS[name]
                    else:
                        a = TRAP + len(self.traps) * 4
                        self.traps.append(dll + "!" + name)
                    u.mem_write(imp.address, struct.pack("<Q", a))
        vt = self.put(b"".join(struct.pack("<Q", STUB + k * 16) for k in range(64)))
        obj = self.put(struct.pack("<Q", vt))
        u.mem_write(G_PMEMALLOC, struct.pack("<Q", obj))
        u.hook_add(UC_HOOK_CODE, self.stub, begin=STUB, end=STUB + 0xfff)
        u.hook_add(UC_HOOK_CODE, self.trap, begin=TRAP, end=TRAP + 0xffff)
        # the mesh constructor FUN_180c3d8c0 (also inlined) builds a "meshUtilsKeyValues" KeyValues at +0x165 that
        # nothing on this path reads; its constructor needs the KeyValues system, so it returns at once here
        # the simplifier's aligned allocator thunks (MemAlloc_AllocAlignedFunc 0x181376330 / free 0x181376340), as in
        # qem_emu.py
        u.hook_add(UC_HOOK_CODE, self.aligned_alloc, begin=0x181376330, end=0x181376330)
        u.hook_add(UC_HOOK_CODE, self.aligned_free, begin=0x181376340, end=0x181376340)
        kv = T0_EXPORTS["??0KeyValues@@QEAA@PEBDPEAVIKeyValuesSystem@@_N@Z"]
        u.hook_add(UC_HOOK_CODE, self.ret_this, begin=kv, end=kv)

    def ret(self, uc, rax):
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RAX, rax)

    def aligned_alloc(self, uc, addr, size, data):
        self.ret(uc, self.malloc(uc.reg_read(UC_X86_REG_RCX)))

    def aligned_free(self, uc, addr, size, data):
        self.ret(uc, 0)

    def ret_this(self, uc, addr, size, data):
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RCX))

    def trap(self, uc, addr, size, data):
        raise RuntimeError("import called: " + self.traps[(addr - TRAP) // 4])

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
                uc.mem_write(r, bytes(uc.mem_read(rdx, min(self.sizes.get(rdx, 0), r8))))
        elif slot == 3:
            r = 0
        elif slot == 0x11:
            r = self.sizes.get(rdx, 0)
        else:
            raise RuntimeError("g_pMemAlloc slot 0x%x" % (slot * 8))
        uc.reg_write(UC_X86_REG_RAX, r)

    def call(self, fn, rcx=0, rdx=0, r8=0, r9=0, stack=(), xmm=None):
        u = self.u
        sp = STACK + STACK_SZ - 0x1000
        for k, v in enumerate(stack):
            u.mem_write(sp + 0x20 + 8 * k, struct.pack("<Q", v))
        sp -= 8
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.reg_write(UC_X86_REG_RSP, sp)
        for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)):
            u.reg_write(r, v)
        for reg, val in (xmm or {}).items():
            u.reg_write(reg, struct.unpack("<I", struct.pack("<f", val))[0])
        u.emu_start(fn, DONE)

    def mesh(self, m):
        data, _, idx, nv, stride, _, ni = struct.unpack("<QQQiiii", self.u.mem_read(m, 0x28))
        v = list(struct.unpack("<%df" % (nv * stride), self.u.mem_read(data, nv * stride * 4))) if nv else []
        t = list(struct.unpack("<%di" % ni, self.u.mem_read(idx, ni * 4))) if ni else []
        return v, t, stride


def run(case):
    e = Emu()
    v, t = case["v"], case["t"]
    nv, ni = len(v) // 3, len(t)
    a, b = e.put(b"\0" * 0x1a0), e.put(b"\0" * 0x1a0)
    e.call(0x180c3d8c0, a)  # 0x180ab54a5
    e.call(0x180c3d8c0, b)
    e.call(0x180c3e380, a, nv, ni, 3, stack=(0, 0))  # 0x180ab54d1
    data, _, idx = struct.unpack("<QQQ", e.u.mem_read(a, 0x18))
    if nv: e.u.mem_write(data, struct.pack("<%df" % len(v), *v))
    if ni: e.u.mem_write(idx, struct.pack("<%di" % ni, *t))
    e.call(0x180c3ee00, a, 0, 0, xmm={UC_X86_REG_XMM1: 0.03125})  # 0x180ab551d
    wv, wt, ws = e.mesh(a)
    assert ws == 3
    e.call(0x180d3f6c0, b, a, 0, 0xffffffff, xmm={UC_X86_REG_XMM2: case["e"]})  # 0x180ab5538
    ov, ot, _ = e.mesh(b)
    return {"wv": wv, "wt": wt, "v": ov, "t": ot}


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    res = [run(c) for c in cases]
    json.dump(res, open(sys.argv[2], "w"))
    for c, r in zip(cases, res):
        print(len(c["v"]) // 3, len(c["t"]) // 3, "weld", len(r["wv"]) // 3, len(r["wt"]) // 3, "->", len(r["v"]) // 3, len(r["t"]) // 3)

"""nav_part_emu.py -- 0x1813aace0 (a smart prop part's nav transform, with the rigid lattice deformation 0x180c21e00)
of hammer.dll 20261112 under unicorn, for the bit-exact vectors of
web/src/features/nav-tool/gather/smart-prop-parts.test.ts (docs/re/SMART_PROPS_HAMMER.md §6).

    python nav_part_emu.py <out.json> [cases]

Each case: a part record (+0x40 position, +0x4c scale, +0x50 rotation, +0x60 model scale, +0x98 deform mode), the
transform xf (position, scale lane, rotation) and, for mode 1, a lattice in 0x1809dc900's layout (+0 transform, +0x20
size, +0x2c counts, +0x38 mode, +0x40 / +0x48 points count / data, +0x58 / +0x60 handles, +0x70 flip). The out
transform (+0x10 / +0x20) and the scale vector (+0x30) are read back. tier0's UtlVectorMemory_Alloc and g_pMemAlloc are
served by the harness (a bump heap; Free does nothing).
"""
import json
import math
import os
import random
import struct
import sys

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RIP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from trace_emu import Emu, TRAP, DONE, STACK, STACK_SZ, f32, fbits  # noqa: E402

MEMALLOC_OBJ = 0x7ffc_0000


class NavEmu(Emu):
    def __init__(self):
        super().__init__()
        u = self.u
        # g_pMemAlloc: a fake IMemAlloc whose vtable slots all trap to "memalloc"
        u.mem_map(MEMALLOC_OBJ, 0x1000)
        self.slot_base = len(self.traps)
        for k in range(32):
            self.traps.append("memalloc#%d" % k)
        vt = MEMALLOC_OBJ + 0x100
        u.mem_write(vt, b"".join(struct.pack("<Q", TRAP + (self.slot_base + k) * 4) for k in range(32)))
        u.mem_write(MEMALLOC_OBJ, struct.pack("<Q", vt))
        self.memalloc_ptr = MEMALLOC_OBJ + 0x200
        u.mem_write(self.memalloc_ptr, struct.pack("<Q", MEMALLOC_OBJ))
        for i, name in enumerate(self.traps[:self.slot_base]):
            if name.endswith("!g_pMemAlloc"):
                # the import slot holds the address of the g_pMemAlloc variable
                addr = self._import_slot(i)
                u.mem_write(addr, struct.pack("<Q", self.memalloc_ptr))
        u.hook_add(UC_HOOK_CODE, self._trap, begin=TRAP, end=TRAP + 0x10000)
        # QEMU sums DPPS lanes in order (((0 + 1) + 2) + 3); the CPU adds the pairs (Intel SDM DPPS: Temp1 = 0 + 1,
        # Temp2 = 2 + 3, Temp1 + Temp2). Every dpps of the functions run here is executed by the hook instead.
        from capstone import Cs, CS_ARCH_X86, CS_MODE_64
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)
        self.md.detail = True
        self.dpps = {}
        for lo, hi in ((0x180bf0000, 0x180c30000), (0x1813aa000, 0x1813ac000)):
            code = bytes(u.mem_read(lo, hi - lo))
            k = code.find(b"\x0f\x3a\x40")
            while k >= 0:
                for back in (1, 2):  # 66 [REX] 0f 3a 40
                    st = lo + k - back
                    ins = next(self.md.disasm(bytes(u.mem_read(st, 16)), st), None)
                    if ins and ins.mnemonic == "dpps" and ins.size >= back + 4:
                        self.dpps[st] = ins
                k = code.find(b"\x0f\x3a\x40", k + 1)
        for a in self.dpps:
            u.hook_add(UC_HOOK_CODE, self._dpps, begin=a, end=a)
        # the static initialisers 0x180058a00 / 0x180058a10 / 0x180058a20 fill the axes 0x180c03ad0 reads (0x18251ce00 X,
        # 0x18251ce20 Y, 0x18251ce40) from 0x181e51f00 / 0x181e51f20 / ..
        for init in (0x180058a00, 0x180058a10, 0x180058a20):
            self.call(init)

    def _import_slot(self, i):
        import pefile
        pe = pefile.PE(os.path.join(r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries", "hammer_20261112.dll"))
        k = 0
        for d in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in d.imports:
                if k == i:
                    return imp.address
                k += 1
        raise KeyError(i)

    def _dpps(self, u, addr, size, _):
        ins = self.dpps[addr]
        d, src, imm = ins.operands
        assert d.type == 1 and src.type == 1, "dpps with a memory operand at %x" % addr
        rd = lambda r: struct.unpack("<4f", u.reg_read(r).to_bytes(16, "little"))
        a, b = rd(d.reg), rd(src.reg)
        m = imm.imm
        t = [f32(a[k] * b[k]) if m >> (4 + k) & 1 else 0.0 for k in range(4)]
        r = f32(f32(t[0] + t[1]) + f32(t[2] + t[3]))
        out = [r if m >> k & 1 else 0.0 for k in range(4)]
        u.reg_write(d.reg, int.from_bytes(struct.pack("<4f", *out), "little"))
        u.reg_write(UC_X86_REG_RIP, addr + ins.size)

    def _ret(self, value):
        u = self.u
        sp = u.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(u.mem_read(sp, 8)))[0]
        u.reg_write(UC_X86_REG_RSP, sp + 8)
        u.reg_write(UC_X86_REG_RAX, value)
        u.reg_write(UC_X86_REG_RIP, ret)

    def _trap(self, u, addr, size, _):
        name = self.traps[(addr - TRAP) // 4]
        rcx, rdx, r8, r9 = (u.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        if name.endswith("UtlVectorMemory_Alloc"):
            # (old memory, bool own, new bytes, old bytes): a new block with the old bytes copied
            p = self.alloc(r8)
            if rcx and r9:
                u.mem_write(p, bytes(u.mem_read(rcx, min(r9, r8))))
            return self._ret(p)
        if name.endswith("UtlVectorMemory_CalcNewAllocationCount"):
            return self._ret(r8)  # (current, grow, new count, item bytes): the capacity only
        if name.endswith("UtlVectorMemory_FailedAllocation"):
            raise RuntimeError("allocation failed")
        if name.startswith("memalloc#"):
            slot = int(name[9:])
            if slot in (1, 2):  # Alloc(size) variants
                return self._ret(self.alloc(rdx))
            return self._ret(0)  # Free and the rest
        raise RuntimeError("import " + name)

    def call5(self, fn, a, b, c, d, e):
        u = self.u
        sp = STACK + STACK_SZ - 0x1000
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.mem_write(sp + 0x28, struct.pack("<Q", e))
        u.reg_write(UC_X86_REG_RSP, sp)
        for r, v in ((UC_X86_REG_RCX, a), (UC_X86_REG_RDX, b), (UC_X86_REG_R8, c), (UC_X86_REG_R9, d)):
            u.reg_write(r, v)
        u.emu_start(fn, DONE, count=50_000_000)
        rip = u.reg_read(UC_X86_REG_RIP)
        if rip != DONE:
            raise RuntimeError("stopped at %x" % rip)


def rand_q(rng):
    q = [rng.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    return [f32(v / n) for v in q]


def make_case(rng):
    mode = rng.choice([0, 1, 1, 1, 2])
    part = {"position": [f32(rng.uniform(-64, 64)) for _ in range(3)], "scale": f32(rng.choice([1, rng.uniform(0.5, 2)])),
            "rotation": rand_q(rng), "modelScale": [f32(rng.uniform(0.5, 2)) for _ in range(3)], "deformMode": mode}
    xf = {"p": [f32(rng.uniform(-500, 500)) for _ in range(3)] + [f32(rng.choice([1, rng.uniform(0.25, 3)]))], "q": rand_q(rng)}
    case = {"part": part, "xf": xf, "lattice": None}
    if mode == 1 and rng.random() < 0.9:
        counts = [rng.randint(1, 3) for _ in range(3)]
        size = [f32(rng.uniform(32, 256)) for _ in range(3)]
        lmode = rng.randint(0, 3)
        n = (counts[0] + 1) * (counts[1] + 1) * (counts[2] + 1)
        pts = []
        yz = (counts[2] + 1) * (counts[1] + 1)
        for i in range(n):
            r = i % yz
            base = [i // yz / counts[0] * size[0], (r % (counts[1] + 1)) / counts[1] * size[1], (r // (counts[1] + 1)) / counts[2] * size[2]]
            pts += [f32(b + rng.uniform(-8, 8)) for b in base]
        handles = [f32(pts[(i // 2) * 3 + k] + rng.uniform(-12, 12)) for i in range(n * 2) for k in range(3)]
        lxf = {"p": [f32(xf["p"][k] + rng.uniform(-100, 100)) for k in range(3)] + [f32(1)], "q": rand_q(rng)}
        if rng.random() < 0.1:
            size[rng.randint(0, 2)] = f32(0)  # not valid: the transform stays
        case["lattice"] = {"xf": lxf, "size": size, "counts": counts, "mode": lmode, "points": pts, "handles": handles, "flip": rng.random() < 0.3}
    return case


def run_case(e, c):
    e.reset_heap()
    p, x, l = c["part"], c["xf"], c["lattice"]
    rec = bytearray(0xa0)
    struct.pack_into("<3ff4f", rec, 0x40, *p["position"], p["scale"], *p["rotation"])
    struct.pack_into("<3f", rec, 0x60, *p["modelScale"])
    struct.pack_into("<i", rec, 0x98, p["deformMode"])
    part = e.alloc(0xa0, bytes(rec))
    xf = e.alloc(0x20, struct.pack("<8f", *x["p"], *x["q"]))
    lat = 0
    if l:
        pts = e.alloc(len(l["points"]) * 4, struct.pack("<%df" % len(l["points"]), *l["points"]))
        hs = e.alloc(len(l["handles"]) * 4, struct.pack("<%df" % len(l["handles"]), *l["handles"]))
        b = bytearray(0x78)
        struct.pack_into("<8f", b, 0, *l["xf"]["p"], *l["xf"]["q"])
        struct.pack_into("<3f3ii", b, 0x20, *l["size"], *l["counts"], l["mode"])
        struct.pack_into("<iiQ", b, 0x40, len(l["points"]) // 3, len(l["points"]) // 3, pts)
        struct.pack_into("<iiQ", b, 0x58, len(l["handles"]) // 3, len(l["handles"]) // 3, hs)
        b[0x70] = 1 if l["flip"] else 0
        lat = e.alloc(0x78, bytes(b))
    out4 = e.alloc(0x20)
    out5 = e.alloc(0x10)
    e.call5(0x1813aace0, part, xf, lat if p["deformMode"] == 1 else 0, out4, out5)
    return {"xf": e.bits(out4, 8), "scales": e.bits(out5, 3)}


def main():
    out = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    rng = random.Random(0x5ba7)
    e = NavEmu()
    cases = []
    for _ in range(n):
        c = make_case(rng)
        c["expect"] = run_case(e, c)
        cases.append(c)
    json.dump(cases, open(out, "w"), indent=None)
    print(len(cases), "cases,", sum(1 for c in cases if c["lattice"]), "with a lattice")


if __name__ == "__main__":
    main()

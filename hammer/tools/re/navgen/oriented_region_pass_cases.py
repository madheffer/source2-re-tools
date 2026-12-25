"""The oriented region pass 0x18008d7c0 (navsystem.dll 20261124: distance seeds + spread 0x18008dee0, regions
0x180098140, cell / link writes, polygon builder 0x18009d630) on the fields of oriented_build_cases.py, run in
unicorn: writes web/src/lib/navgen/recast/oriented-regions-pass.vectors.json.

nav_gen_oriented_max_region_range is set through its ConVar data (pointer at 0x1801386c8, value +0x58); tier0
RandomInt (only called when no cell has an open link) is a stub that records its range and returns a chosen cell."""
import json, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nav_emu import NavEmu
from oriented_emu import OField
from oriented_simplify_cases import f32
from oriented_build_cases import make, read_vec
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "navgen",
                   "recast", "oriented-regions-pass.vectors.json")


def main():
    rng = random.Random(11)
    e = NavEmu()
    rnd = {"calls": [], "ret": 0}

    def random_int(uc):
        rnd["calls"].append([uc.reg_read(UC_X86_REG_RCX) & 0xFFFFFFFF, uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF])
        e.ret(uc, rnd["ret"])
    stub = e.stub(random_int)
    for imp in e.nav.DIRECTORY_ENTRY_IMPORT:
        for i in imp.imports:
            if i.name == b"RandomInt":
                e.u.mem_write(i.address, struct.pack("<Q", stub))
    cv = e.malloc(0x80)
    e.u.mem_write(0x1801386C8, struct.pack("<Q", cv))
    cases = []
    for k in range(14):
        F, _ = make(rng, rng.choice([10, 13, 16]))
        rangeDeg = f32(rng.choice([15.0, 15.0, 4.0]))
        e.u.mem_write(cv + 0x58, struct.pack("<f", rangeDeg))
        N = F["nx"]
        open_mode = k % 3
        for c in F["cells"]:
            c["f1a4"], c["h1a2"] = 0, 0
            x, y = c["col"] % N, c["col"] // N
            c["hasOpen"] = 1 if open_mode == 0 and (x == 0 or y == 0) else 1 if open_mode == 1 and rng.random() < 0.03 else 0
            c["up"] = [f32(v) for v in c["up"]]
        if k % 4 == 3:  # a second band of cells with a tilted up: other regions by direction
            for c in F["cells"]:
                if c["col"] % N > N // 2:
                    c["up"] = [f32(0.5), f32(0.0), f32(0.8660254)]
        rnd["calls"], rnd["ret"] = [], rng.randrange(len(F["cells"]))
        fd = OField(e, F)
        maxEdge = f32(F["cs"] * rng.choice([4, 7, 12]))
        e.call(0x18008D7C0, fd.addr, 0, ("f", f32(5.0)), ("f", maxEdge))
        n, _, cm = read_vec(e, fd.addr + 0xC0)
        cells = []
        for i in range(n):
            a = cm + i * 0x1B8
            h, r = struct.unpack("<Hi", e.rd(a + 0x1A2, 6))
            i8 = [struct.unpack("<i", e.rd(a + 8 + 4 * 0x44 + 4 + l * 0x10 + 8, 4))[0] for l in range(4)]
            cells.append([h, r] + i8)
        maxDist = struct.unpack("<H", e.rd(fd.addr + 0xE0, 2))[0]
        rn, _, rm = read_vec(e, fd.addr + 0xE8)
        outlines = []
        for r in range(rn):
            on, _, om = read_vec(e, rm + r * 0x50 + 0x38)
            outlines.append([list(struct.unpack("<ii", e.rd(om + 8 * i, 8))) for i in range(on)])
        tn, _, tm = read_vec(e, fd.addr + 0x118)
        tris = []
        for r in range(tn):
            vn, _, vm = read_vec(e, tm + r * 0x18)
            tris.append([list(struct.unpack("<6f", e.rd(vm + 0x18 * i, 0x18))) for i in range(vn)])
        cases.append({"F": F, "rangeDeg": rangeDeg, "maxEdge": maxEdge, "random": rnd["calls"], "randomRet": rnd["ret"],
                      "cells": cells, "maxDist": maxDist, "outlines": outlines, "tris": tris})
        print(k, "cells", n, "random", rnd["calls"], "maxDist", maxDist, "regions", rn, "tris", [len(t) // 3 for t in tris])
    with open(OUT, "w") as fh:
        json.dump({"source": "tools/re/navgen/oriented_region_pass_cases.py (navsystem.dll 20261124 in unicorn)",
                   "cases": cases}, fh, separators=(",", ":"))


if __name__ == "__main__":
    main()

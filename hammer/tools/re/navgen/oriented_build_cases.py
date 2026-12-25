"""The oriented polygon builder 0x18009d630 (navsystem.dll 20261124) on generated fields, run in unicorn: writes
web/src/lib/navgen/recast/oriented-polys-build.vectors.json.

A field: one cell per column of a masked grid (rectangles cut out as holes) on a stepped height z = h(x, y), the top
face (4) flagged and linked to its grid neighbours (link l over corner edge l -> l + 1: y - 1, x + 1, y + 1, x - 1;
the neighbour's matching link is l + 2), regions by vertical / horizontal bands, link +0x08 the neighbour's region,
+0x0d set on the grid's outer edge; one column entry per cell so the snap finds the surface. The vectors hold the
field and the dll's +0xe8 records (outer, holes, outline), +0x100 classes and +0x118 vertices after the call."""
import json, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nav_emu import NavEmu
from oriented_emu import OField
from oriented_simplify_cases import f32
from oriented_detail_cases import unit

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "navgen",
                   "recast", "oriented-polys-build.vectors.json")
STEP = [(0, -1), (1, 0), (0, 1), (-1, 0)]


def make(rng, N):
    cs = f32(rng.choice([1.3, 1.7, 2.1]))
    mask = [[True] * N for _ in range(N)]
    for _ in range(rng.randrange(0, 3)):
        w, h = rng.randint(1, 3), rng.randint(1, 3)
        x0, y0 = rng.randint(2, N - w - 2), rng.randint(2, N - h - 2)
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                mask[y][x] = False
    sx, sy = rng.choice([0, 0.2, 0.35]), rng.choice([0, 0.25])
    base = N // 2
    hz = lambda x, y: base + int(sx * x + sy * y)
    nreg = rng.choice([1, 2, 3])
    split = sorted(rng.sample(range(3, N - 3), nreg - 1))
    vert = rng.random() < 0.5
    reg = lambda x, y: sum(1 for s in split if (x if vert else y) >= s)
    idx = {}
    for y in range(N):
        for x in range(N):
            if mask[y][x]:
                idx[(x, y)] = len(idx)
    cells, cols = [], []
    for (x, y), i in idx.items():
        links = []
        for l, (dx, dy) in enumerate(STEP):
            j = idx.get((x + dx, y + dy), -1)
            edge = not (0 <= x + dx < N and 0 <= y + dy < N)
            nr = reg(x + dx, y + dy) if j != -1 else -1
            links.append([j, 4 if j != -1 else 6, (l + 2) & 3 if j != -1 else 0xFF, nr, 0, 1 if edge else 0, 0])
        empty = [[-1, 6, 0xFF, -1, 0, 0, 0]] * 4
        faces = [[0, 0, empty]] * 4 + [[1, 0, links], [0, 0, empty]]
        cells.append({"col": x + y * N, "z": hz(x, y), "up": unit([rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 1]),
                      "f1a4": reg(x, y), "heightClass": rng.randrange(0, 4), "faces": faces})
        cols.append([x + y * N, hz(x, y), i])
    F = {"cs": cs, "cs2": cs, "bmin": [f32(rng.uniform(-60, 60)) for _ in range(3)], "nx": N, "ny": N, "nz": N,
         "border": rng.choice([0, 2]), "maxClimb": f32(cs * 1.2), "detailSampleDist": f32(cs * rng.choice([1.0, 2.0])),
         "detailMaxErrorSq": f32(rng.choice([0.3, 0.8]) ** 2), "cells": cells, "columns": cols}
    return F, nreg


def read_vec(e, at):
    return struct.unpack("<iiQ", e.rd(at, 0x10))


def main():
    rng = random.Random(7)
    e = NavEmu()
    cases = []
    for k in range(16):
        F, nreg = make(rng, rng.choice([10, 13, 16]))
        fd = OField(e, F)
        maxEdge = f32(F["cs"] * rng.choice([4, 7, 12]))
        e.call(0x18009D630, fd.addr, nreg, ("f", f32(5.0)), ("f", maxEdge))
        n, _, rm = read_vec(e, fd.addr + 0xE8)
        regions = []
        for r in range(n):
            a = rm + r * 0x50
            outer = struct.unpack("<i", e.rd(a, 4))[0]
            hn, _, hm = read_vec(e, a + 8)
            on, _, om = read_vec(e, a + 0x38)
            regions.append({"outer": outer, "holes": list(struct.unpack("<%di" % hn, e.rd(hm, 4 * hn))) if hn else [],
                            "outline": [list(struct.unpack("<ii", e.rd(om + 8 * i, 8))) for i in range(on)]})
        cn, _, cm = read_vec(e, fd.addr + 0x100)
        cls = list(e.rd(cm, cn)) if cn else []
        tn, _, tm = read_vec(e, fd.addr + 0x118)
        tris = []
        for r in range(tn):
            vn, _, vm = read_vec(e, tm + r * 0x18)
            tris.append([list(struct.unpack("<6f", e.rd(vm + 0x18 * i, 0x18))) for i in range(vn)])
        cases.append({"F": F, "regionCount": nreg, "maxEdge": maxEdge, "regions": regions, "classes": cls,
                      "tris": tris})
        print(k, "cells", len(F["cells"]), "regions", nreg, "outlines", [len(r["outline"]) for r in regions],
              "tris", [len(t) // 3 for t in tris])
    with open(OUT, "w") as fh:
        json.dump({"source": "tools/re/navgen/oriented_build_cases.py (navsystem.dll 20261124 in unicorn)",
                   "cases": cases}, fh, separators=(",", ":"))


if __name__ == "__main__":
    main()

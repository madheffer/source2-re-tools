"""The oriented erode 0x180091df0 (navsystem.dll 20261124: links 0x18008db40, erode, links again) on generated small
fields, run in unicorn: writes web/src/lib/navgen/recast/oriented-erode.vectors.json.

A field: a stepped surface (one cell per column at z = h(x, y), the top face flagged, some side faces flagged where
the neighbour column is lower), some columns cut out, solid entries (-1) stacked over a few cells, tilted ups and a
few height classes. The vectors hold the field before and, after the call, every cell (column, z, failed / open bytes,
height class, faces with their links) and every column's slots in slot order."""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nav_emu import NavEmu
from oriented_emu import OField, vec_hdr
from oriented_simplify_cases import f32
from oriented_detail_cases import unit

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "navgen",
                   "recast", "oriented-erode.vectors.json")
SIDES = [(0, -1), (1, 0), (0, 1), (-1, 0)]  # faces 0..3


def make(rng, N):
    base = N // 2
    ph = rng.uniform(0, 6.28)
    amp = rng.choice([0, 1, 2])
    h = lambda x, y: base + int(round(amp * math.sin(x * 0.6 + ph) * math.cos(y * 0.45)))
    holes = set()
    for _ in range(rng.randrange(0, 3)):
        x0, y0 = rng.randrange(2, N - 3), rng.randrange(2, N - 3)
        for y in range(y0, y0 + rng.randint(1, 2)):
            for x in range(x0, x0 + rng.randint(1, 3)):
                holes.add((x, y))
    cells, cols = [], []
    empty = [[-1, 6, 0xFF, -1, 0, 0, 0]] * 4
    for y in range(N):
        for x in range(N):
            if (x, y) in holes:
                continue
            z = h(x, y)
            faces = [[0, 0, empty] for _ in range(6)]
            faces[4] = [1, 0, empty]
            for k, (dx, dy) in enumerate(SIDES):
                nx_, ny_ = x + dx, y + dy
                if 0 <= nx_ < N and 0 <= ny_ < N and (nx_, ny_) not in holes and h(nx_, ny_) < z:
                    faces[k] = [1, 0, empty]
            cells.append({"col": x + y * N, "z": z, "up": unit([rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 1]),
                          "heightClass": rng.choice([0, 0, 0, 0, 1, 2]), "faces": faces, "h1a2": 0xFFFF, "f1a4": 0})
            cols.append([x + y * N, z, len(cells) - 1])
    for _ in range(rng.randrange(1, 5)):
        c = rng.choice(cells)
        for dz in range(rng.choice([1, 2, 3]), 4):
            cols.append([c["col"], c["z"] + dz, -1])
    cs = f32(rng.choice([2.5, 3.0]))
    F = {"cs": cs, "cs2": cs, "bmin": [f32(rng.uniform(-100, 100)) for _ in range(3)], "nx": N, "ny": N, "nz": N + 4,
         "border": rng.choice([0, 3, 5]), "maxClimb": f32(cs * rng.choice([1.0, 1.5, 2.2])),
         "cosTol": f32(math.cos(math.radians(15.0))), "cells": cells, "columns": cols}
    return F


def read_field(e, fd, N):
    n, _, cm = struct.unpack("<iiQ", e.rd(fd.addr + 0xC0, 0x10))
    cells = []
    for i in range(n):
        b = e.rd(cm + i * 0x1B8, 0x1B8)
        col, z = struct.unpack_from("<ii", b, 0)
        faces = []
        for k in range(6):
            o = 8 + k * 0x44
            links = [list(struct.unpack_from("<iBBxxiBBBx", b, o + 4 + l * 0x10)) for l in range(4)]
            faces.append([b[o], b[o + 1], links])
        cells.append({"col": col, "z": z, "failed": b[0x1A0], "hasOpen": b[0x1A1], "heightClass": b[0x1B4],
                      "faces": faces})
    columns = []
    for c in range(N * N):
        a = fd.cols + c * 0x20
        memn, ptr, count, buckets = struct.unpack("<xxxxIQII", e.rd(a, 0x18))
        slots = [list(struct.unpack("<Iii", e.rd(ptr + 12 * i, 12))) for i in range(buckets)] if buckets else []
        columns.append([count, buckets, slots])
    return cells, columns


def main():
    rng = random.Random(5)
    e = NavEmu()
    cases = []
    for k in range(10):
        N = rng.choice([8, 10, 12])
        F = make(rng, N)
        fd = OField(e, F)
        radius = rng.choice([1, 2, 3])
        e.call(0x180091DF0, fd.addr, radius, F["border"])
        cells, columns = read_field(e, fd, N)
        cases.append({"F": F, "radius": radius, "cells": cells, "columns": columns})
        print(k, "N", N, "cells", len(F["cells"]), "->", len(cells), "radius", radius, "border", F["border"])
    with open(OUT, "w") as fh:
        json.dump({"source": "tools/re/navgen/oriented_erode_cases.py (navsystem.dll 20261124 in unicorn)",
                   "cases": cases}, fh, separators=(",", ":"))


if __name__ == "__main__":
    main()

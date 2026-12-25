"""Triangle detail of the oriented voxel path (navsystem.dll 20261124) on generated fields, run in unicorn: edge
detail 0x18009ec80, inner samples 0x18009a880 and their insertion 0x1800a04a0 (snap 0x180097c50 on the field's
column entries). Writes web/src/lib/navgen/recast/oriented-detail.vectors.json.

A field: a bumpy voxel surface z = h(x, y) (one column entry per column); a triangle a little off it with tilted ups.
The vectors hold the triangle, 0x18009ec80's vertices and triangles, 0x18009a880's samples and the vertices /
triangles after 0x1800a04a0 (run on the dll's own outputs)."""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nav_emu import NavEmu
from oriented_emu import OField, vec_hdr
from oriented_simplify_cases import f32

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "navgen",
                   "recast", "oriented-detail.vectors.json")


def unit(v):
    l = math.sqrt(sum(x * x for x in v))
    return [f32(x / l) for x in v]


def make(rng, N, bump):
    cs = f32(rng.choice([1.3, 1.7, 2.1]))
    bmin = [f32(rng.uniform(-50, 50)) for _ in range(3)]
    base = N // 2
    ph = [rng.uniform(0, 6.28) for _ in range(2)]
    h = lambda x, y: base + int(round(bump * math.sin(x * 0.7 + ph[0]) * math.cos(y * 0.5 + ph[1])))
    cols = [[x + y * N, h(x, y), rng.randrange(1, 9)] for y in range(N) for x in range(N)]
    F = {"cs": cs, "cs2": cs, "bmin": bmin, "nx": N, "ny": N, "nz": N, "maxClimb": f32(cs * rng.choice([0.8, 1.5])),
         "detailSampleDist": f32(cs * rng.choice([0.9, 1.6, 2.5])), "detailMaxErrorSq": f32(rng.choice([0.2, 0.6, 1.4]) ** 2),
         "cells": [], "columns": cols}
    def vert():
        x, y = rng.uniform(2, N - 3), rng.uniform(2, N - 3)
        z = base + rng.uniform(-0.6, 1.4)
        pos = [f32(bmin[0] + x * cs), f32(bmin[1] + y * cs), f32(bmin[2] + z * cs)]
        return pos, unit([rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 1.0])
    tri = [vert() for _ in range(3)]
    return F, tri


def read_vec(e, at, size, fmt):
    n, _, m = struct.unpack("<iiQ", e.rd(at, 0x10))
    return [list(struct.unpack(fmt, e.rd(m + size * i, size))) for i in range(n)]


def new_vec(e, items=(), size=0, fmt=""):
    v = e.malloc(0x18)
    m = e.put(b"".join(struct.pack(fmt, *it) for it in items)) if items else 0
    e.u.mem_write(v, vec_hdr(len(items), m))
    return v


def main():
    rng = random.Random(41)
    e = NavEmu()
    cases = []
    for k in range(24):
        F, tri = make(rng, rng.choice([16, 24]), rng.choice([1, 2, 3]))
        fd = OField(e, F)
        P = [e.put(struct.pack("<6f", *p, *u)) for p, u in tri]
        vv, tv = new_vec(e), new_vec(e)
        e.call(0x18009EC80, fd.addr, P[0], P[1], P[2], vv, tv)
        verts = read_vec(e, vv, 0x18, "<6f")
        tris = [t[0] for t in read_vec(e, tv, 4, "<i")]
        sv = new_vec(e)
        e.call(0x18009A880, fd.addr, P[0], P[1], P[2], sv)
        samples = read_vec(e, sv, 0x1c, "<6fI")
        e.call(0x1800A04A0, fd.addr, vv, tv, sv)
        verts2 = read_vec(e, vv, 0x18, "<6f")
        tris2 = [t[0] for t in read_vec(e, tv, 4, "<i")]
        cases.append({"F": F, "tri": [p + u for p, u in tri], "verts": verts, "tris": tris, "samples": samples,
                      "verts2": verts2, "tris2": tris2})
        print(k, "edge verts", len(verts), "tris", len(tris) // 3, "samples", len(samples), "final", len(verts2),
              len(tris2) // 3)
    with open(OUT, "w") as fh:
        json.dump({"source": "tools/re/navgen/oriented_detail_cases.py (navsystem.dll 20261124 in unicorn)",
                   "cases": cases}, fh, separators=(",", ":"))


if __name__ == "__main__":
    main()

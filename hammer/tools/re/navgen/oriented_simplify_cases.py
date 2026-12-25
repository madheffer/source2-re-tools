"""Contour simplification 0x18009b150 and winding 0x180095ca0 (navsystem.dll 20261124) on generated contours, run
in unicorn: writes web/src/lib/navgen/recast/oriented-polys-simplify.vectors.json.

Each case: a field (oriented_emu.OField description) and one raw contour around a lattice rectangle in the XY, XZ or
YZ plane; every lattice point is a random corner of the voxel it bounds. Regions / border classes change at random
points (or never, for the extreme-point fallback)."""
import json, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nav_emu import NavEmu
from oriented_emu import OField

f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
CORNER = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "navgen",
                   "recast", "oriented-polys-simplify.vectors.json")


def loop_points(plane, w, h, o):
    pts = []
    for t in range(w):
        pts.append((t, 0))
    for t in range(h):
        pts.append((w, t))
    for t in range(w, 0, -1):
        pts.append((t, h))
    for t in range(h, 0, -1):
        pts.append((0, t))
    out = []
    for a, b in pts:
        if plane == "xy":
            out.append((o[0] + a, o[1] + b, o[2]))
        elif plane == "xz":
            out.append((o[0] + a, o[1], o[2] + b))
        else:
            out.append((o[0], o[1] + a, o[2] + b))
    return out


def unit(rng, base):
    v = [base[k] + rng.uniform(-0.3, 0.3) for k in range(3)]
    l = sum(x * x for x in v) ** 0.5
    return [f32(x / l) for x in v]


def make_case(rng, plane, w, h, breaks, reverse=False):
    N = 24
    o = (rng.randint(1, 4), rng.randint(1, 4), rng.randint(1, 4))
    pts = loop_points(plane, w, h, o)
    if reverse:
        pts = pts[::-1]
    rot = rng.randrange(len(pts))
    pts = pts[rot:] + pts[:rot]
    normal = {"xy": (0, 0, 1), "xz": (0, -1, 0), "yz": (1, 0, 0)}[plane]
    cells, raw = [], []
    region, border = 3, 5
    for i, p in enumerate(pts):
        k = rng.randrange(8)
        v = [p[a] - CORNER[k][a] for a in range(3)]
        cells.append({"col": v[0] + v[1] * N, "z": v[2], "up": unit(rng, normal), "f1a4": 1})
        if breaks and rng.random() < breaks:
            if rng.random() < 0.5:
                region = rng.choice([0, 2, 3, 7])
            else:
                border = rng.choice([0, 1, 2, 3, 4, 5, 5])
        raw.append([i, k, region, border])
    F = {"cs": f32(2.3), "cs2": f32(2.3), "bmin": [f32(-31.57), f32(12.29), f32(-7.03)], "nx": N, "ny": N, "nz": N,
         "cells": cells}
    return F, raw


def main():
    rng = random.Random(11)
    specs = []
    for plane in ("xy", "xz", "yz"):
        for w, h in ((6, 3), (3, 9), (12, 12), (1, 1), (2, 1)):
            for j, breaks in enumerate((0, 0.1, 0.35)):
                err, edge = ((f32(5.0), f32(12.0)), (f32(1.5), f32(3.0)), (f32(0.25), f32(40.0)))[(j + w) % 3]
                specs.append((plane, w, h, breaks, err, edge, rng.random() < 0.5))
    e = NavEmu()
    cases = []
    for plane, w, h, breaks, err, edge, rev in specs:
        F, raw = make_case(rng, plane, w, h, breaks, rev)
        fd = OField(e, F)
        ct = e.malloc(0x30)
        fd.write_contour(ct, raw)
        r, _ = e.call(0x18009B150, fd.addr, ct, ("f", err), ("f", edge))
        res = fd.read_contour(ct)
        hole = None
        if r & 0xFF and res["simp"]:
            h_, _ = e.call(0x180095CA0, fd.addr, ct)
            hole = bool(h_ & 0xFF)
        cases.append({"F": F, "raw": raw, "maxError": err, "maxEdge": edge, "ok": bool(r & 0xFF),
                      "simp": res["simp"], "hole": hole})
    with open(OUT, "w") as fh:
        json.dump({"source": "tools/re/navgen/oriented_simplify_cases.py (navsystem.dll 20261124 in unicorn)",
                   "cases": cases}, fh, separators=(",", ":"))
    print(len(cases), "cases;", sum(c["ok"] for c in cases), "ok;", sum(1 for c in cases if c["hole"]), "holes")


if __name__ == "__main__":
    main()

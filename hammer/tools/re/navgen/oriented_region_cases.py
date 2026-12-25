"""Hole merge 0x18009c720 and ear clipping 0x1800a0da0 (navsystem.dll 20261124) on generated regions, run in
unicorn: writes web/src/lib/navgen/recast/oriented-polys-region.vectors.json.

A region: an outer lattice rectangle loop and 0..3 inner rectangle loops (reversed), in the XY, XZ or YZ plane, each
simplified by the dll (0x18009b150) and sorted into outline / holes by 0x180095ca0 as 0x18009d630 does. The vectors
hold the simplified contours (the port's input), the outline the dll writes and its triangles."""
import json, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nav_emu import NavEmu
from oriented_emu import OField, vec_hdr
from oriented_simplify_cases import loop_points, unit, f32, CORNER

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "navgen",
                   "recast", "oriented-polys-region.vectors.json")


def make_region(rng, plane, w, h, holes):
    N = 32
    o = (rng.randint(1, 3), rng.randint(1, 3), rng.randint(1, 3))
    normal = {"xy": (0, 0, 1), "xz": (0, -1, 0), "yz": (1, 0, 0)}[plane]
    loops = [loop_points(plane, w, h, o)]
    for hx, hy, hw, hh in holes:
        if plane == "xy":
            ho = (o[0] + hx, o[1] + hy, o[2])
        elif plane == "xz":
            ho = (o[0] + hx, o[1], o[2] + hy)
        else:
            ho = (o[0], o[1] + hx, o[2] + hy)
        loops.append(loop_points(plane, hw, hh, ho)[::-1])
    cells, contours = [], []
    for lp in loops:
        rot = rng.randrange(len(lp))
        lp = lp[rot:] + lp[:rot]
        raw = []
        border = 5
        for p in lp:
            k = rng.randrange(8)
            v = [p[a] - CORNER[k][a] for a in range(3)]
            cells.append({"col": v[0] + v[1] * N, "z": v[2], "up": unit(rng, normal), "f1a4": 1})
            if rng.random() < 0.08:
                border = rng.choice([0, 1, 2, 3, 4, 5, 5, 5])
            raw.append([len(cells) - 1, k, 0, border])
        contours.append(raw)
    F = {"cs": f32(1.7), "cs2": f32(1.7), "bmin": [f32(5.13), f32(-40.37), f32(3.71)], "nx": N, "ny": N, "nz": N,
         "cells": cells}
    return F, contours


def main():
    rng = random.Random(23)
    specs = []
    for plane in ("xy", "xz", "yz"):
        specs.append((plane, 8, 6, []))
        specs.append((plane, 10, 10, [(3, 3, 3, 2)]))
        specs.append((plane, 14, 9, [(2, 2, 2, 2), (7, 4, 4, 3)]))
        specs.append((plane, 16, 12, [(2, 2, 3, 2), (8, 2, 2, 6), (3, 7, 3, 3)]))
        specs.append((plane, 5, 3, []))
        specs.append((plane, 12, 4, [(4, 1, 4, 1)]))
    e = NavEmu()
    cases = []
    for plane, w, h, holes in specs:
        F, contours = make_region(rng, plane, w, h, holes)
        fd = OField(e, F)
        cts = e.malloc(0x30 * len(contours))
        for i, raw in enumerate(contours):
            fd.write_contour(cts + i * 0x30, raw)
        simp, outer, hole_list = [], -1, []
        for i in range(len(contours)):
            r, _ = e.call(0x18009B150, fd.addr, cts + i * 0x30, ("f", f32(1.5)), ("f", f32(12.0)))
            if not (r & 0xFF):
                e.u.mem_write(cts + i * 0x30 + 0x18, struct.pack("<i", 0))
            c = fd.read_contour(cts + i * 0x30)
            simp.append(c["simp"])
            if c["simp"]:
                hl, _ = e.call(0x180095CA0, fd.addr, cts + i * 0x30)
                if hl & 0xFF:
                    hole_list.append(i)
                else:
                    outer = i
        rg = e.malloc(0x50)
        hm = e.put(struct.pack("<%di" % len(hole_list), *hole_list)) if hole_list else 0
        e.u.mem_write(rg, struct.pack("<ii", outer, 0) + vec_hdr(len(hole_list), hm) + vec_hdr(len(contours), cts) +
                      vec_hdr(0, 0))
        e.u.mem_write(fd.addr + 0xE8, vec_hdr(1, rg))
        e.call(0x18009C720, fd.addr, rg)
        n, _, pm = struct.unpack("<iiQ", e.rd(rg + 0x38, 0x10))
        outline = [list(struct.unpack("<ii", e.rd(pm + 8 * i, 8))) for i in range(n)]
        out = e.malloc(0x18)
        e.u.mem_write(out, vec_hdr(0, 0))
        ok, _ = e.call(0x1800A0DA0, fd.addr, 0, out)
        on, _, om = struct.unpack("<iiQ", e.rd(out, 0x10))
        tris = [list(struct.unpack("<6f", e.rd(om + 0x18 * i, 0x18))) for i in range(on)]
        cases.append({"F": F, "contours": contours, "simp": simp, "outer": outer, "holes": hole_list,
                      "outline": outline, "ok": bool(ok & 0xFF), "tris": tris})
        print(plane, w, h, len(holes), "outer", outer, "holes", hole_list, "outline", len(outline), "tris", on // 3,
              "ok", bool(ok & 0xFF))
    with open(OUT, "w") as fh:
        json.dump({"source": "tools/re/navgen/oriented_region_cases.py (navsystem.dll 20261124 in unicorn)",
                   "cases": cases}, fh, separators=(",", ":"))


if __name__ == "__main__":
    main()

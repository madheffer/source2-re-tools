"""draw_part_emu.py -- 0x1813aa9d0 (a smart prop part's draw matrix, with the rigid lattice deformation 0x180c1ed40 /
0x180c226a0 for deform mode 1) run by hammer.dll 20261112 under unicorn, for web/src/features/smart-props/
part-matrix.test.ts. Same emulator and cases as nav_part_emu.py.
    python draw_part_emu.py <out.json> [cases]
"""
import json, random, struct, sys
sys.path.insert(0, __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0])
from nav_part_emu import NavEmu, make_case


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
    out = e.alloc(0x30)
    e.call5(0x1813aa9d0, part, xf, lat, out, 0)  # the deformer is read only for +0x98 == 1
    return {"m": e.bits(out, 12)}


def main():
    out = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    rng = random.Random(0xd7a1)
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

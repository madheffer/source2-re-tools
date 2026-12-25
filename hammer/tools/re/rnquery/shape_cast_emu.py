"""Shape vf 0x40 box casts of vphysics2.dll 20261124 run in unicorn (rn_emu.py): the expected outputs of
web/src/lib/navgen/rn-query/shape-cast.ts.

    python shape_cast_cases.py cases.json
    python shape_cast_emu.py cases.json web/src/lib/navgen/rn-query/shape-cast.vectors.json
case: {"kind": "sphere" | "capsule" | "hull" | "mesh", "xf": 12 floats, "start", "delta", "ext": 3 floats, "maxf": float,
       sphere: "c", "r"; capsule: "p0", "p1", "r"; hull: "pts" (flat floats), "point", "scale";
       mesh: "mesh" {min, max, nodes [[minx, miny, minz, word, maxx, maxy, maxz, word]], vertices, triangles,
       adjacency, materials, flags}, "scale" (3), "scaled", "nmat"}
out:  [{"case": case, "expect": {"hit": bool, "fraction", "point", "normal", "feature", "solid", "surface"}}]

Shape fields (read in the functions): sphere centre +0xb8 radius +0xc4 (0x18024bc00); capsule p0 +0xb8, p1 +0xc4,
radius +0xd0 (0x18024e6b0); hull scale +0xb8, CRnHull* +0xc0 (0x180250540; 0x180251800 reads the hull point +0x00,
the vertex count +0x70 and 12-byte vertices at +0x78, into a 16-entry inline vector: more vertices would call the
allocator import, so cases keep <= 16); mesh scale +0xb8, CRnMesh* +0xc8, scaled byte +0xd1, material table count
+0xd8 / 0x30-byte entries +0xe0 (0x1802421c0). CRnMesh: box +0x00 / +0x0c, (count, pointer) pairs at +0x18 / +0x20
nodes, +0x30 / +0x38 vertices, +0x48 / +0x50 triangles, +0x60 / +0x68 adjacency, +0x90 / +0x98 material bytes,
flags +0xb4. The hit's surface comes back as "own" (shape +0x20) or the material entry's index.
"""
import json, struct, sys
from rn_emu import Emu, f32, amd_rsqrt

RS = amd_rsqrt()

FN = {"sphere": 0x18024bc00, "capsule": 0x18024e6b0, "hull": 0x180250540, "mesh": 0x1802421c0}
# vf 0x10 (ray): (shape, hit, start, dir, max fraction); vtables 0x1803e0f08 / 0x1803e1020 / 0x1803e1130 / 0x1803e0d50
RAY = {"sphere": 0x18024bdc0, "capsule": 0x18024e9b0, "hull": 0x1802505c0, "mesh": 0x180242360}


def hit_block(e):
    # RnShapeHit 0x38: fraction 1, point, normal 0, feature -1 -1, surface 0, solid 0 (0x1801d6a3c..)
    return e.put(struct.pack("<f3f3f2iQ8x", 1.0, 0, 0, 0, 0, 0, 0, -1, -1, 0))


def hull_setup(e, shape, c):
    pts = c["pts"]
    assert len(pts) // 3 <= 16
    vp = e.put(struct.pack("<%df" % len(pts), *pts))
    hull = e.put(b"\0" * 0x100)
    e.u.mem_write(hull, struct.pack("<3f", *c["point"]))
    e.u.mem_write(hull + 0x70, struct.pack("<i4xQ", len(pts) // 3, vp))
    pl = c.get("planes", [])
    e.u.mem_write(hull + 0x88, struct.pack("<i4xQ", len(pl) // 4, e.put(struct.pack("<%df" % len(pl), *pl)) if pl else 0))
    e.u.mem_write(shape + 0xb8, struct.pack("<f4xQ", c["scale"], hull))


def mesh_setup(e, shape, c):
    m = c["mesh"]
    mp = e.put(b"\0" * 0x100)

    def vec(off, data, count):  # (count, pointer) at off - 8 / off
        e.u.mem_write(mp + off - 8, struct.pack("<i4xQ", count, e.put(data) if data else 0))
    e.u.mem_write(mp, struct.pack("<6f", *m["min"], *m["max"]))
    vec(0x20, b"".join(struct.pack("<3fI3fI", *n[0:3], n[3], *n[4:7], n[7]) for n in m["nodes"]), len(m["nodes"]))
    vec(0x38, struct.pack("<%df" % len(m["vertices"]), *m["vertices"]), len(m["vertices"]) // 3)
    vec(0x50, struct.pack("<%di" % len(m["triangles"]), *m["triangles"]), len(m["triangles"]) // 3)
    vec(0x68, struct.pack("<%di" % len(m["adjacency"]), *m["adjacency"]), len(m["adjacency"]))
    vec(0x98, bytes(m["materials"]), len(m["materials"]))
    e.u.mem_write(mp + 0xb4, struct.pack("<I", m["flags"]))
    nmat = c["nmat"]
    tab = e.put(b"\0" * (0x30 * max(nmat, 1)))
    e.mat_tab = tab
    e.u.mem_write(shape + 0xb8, struct.pack("<3f4xQ", *c["scale"], mp))
    e.u.mem_write(shape + 0xd1, bytes([1 if c["scaled"] else 0]))
    e.u.mem_write(shape + 0xd8, struct.pack("<i4xQ", nmat, tab))


EMU = []


def run(c):
    if not EMU:
        EMU.append(Emu(rsqrt=RS))
    e = EMU[0]
    e.reset()
    shape = e.put(b"\0" * 0x100)
    if c["kind"] == "sphere":
        e.u.mem_write(shape + 0xb8, struct.pack("<4f", *c["c"], c["r"]))
    elif c["kind"] == "capsule":
        e.u.mem_write(shape + 0xb8, struct.pack("<7f", *c["p0"], *c["p1"], c["r"]))
    elif c["kind"] == "hull":
        hull_setup(e, shape, c)
    else:
        mesh_setup(e, shape, c)
    hit = hit_block(e)
    st = e.putf(*c["start"])
    dl = e.putf(*c["delta"])
    if c.get("mode") == "ray":
        r = e.call(RAY[c["kind"]], (shape, hit, st, dl), stack=[("f", c["maxf"])]) & 0xff
    else:
        xf = e.putf(*c["xf"])
        ex = e.putf(*c["ext"])
        r = e.call(FN[c["kind"]], (shape, hit, xf, st), stack=[dl, ex, ("f", c["maxf"])]) & 0xff
    b = e.read(hit, 0x38)
    fr, px, py, pz, nx, ny, nz, f0, f1 = struct.unpack("<f3f3f2i", b[:0x24])
    sp = struct.unpack("<Q", b[0x28:0x30])[0]
    surf = None if not r else "own" if sp == shape + 0x20 else (sp - e.mat_tab) // 0x30
    return {"hit": bool(r), "fraction": fr, "point": [px, py, pz], "normal": [nx, ny, nz], "feature": [f0, f1],
            "solid": bool(b[0x30]), "surface": surf}


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    res = [run(c) for c in cases]
    json.dump([{"case": c, "expect": r} for c, r in zip(cases, res)], open(sys.argv[2], "w"), separators=(",", ":"))
    for c, r in zip(cases, res):
        print(c["kind"], r)

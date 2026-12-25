"""IVPhysics2World vf 0x560's type-1 / type-0 path (vphysics2.dll 20261124 0x1801f4e40 -> 0x1801f5360 sphere walk
0x1801da640, or for a radius <= 1e-6 and for type 0 the ray path 0x1801f4750 -> walk 0x1801d9500) run in unicorn on the
seeded worlds of trace_shape_emu.py: the expected record lists of web/src/lib/navgen/rn-query/tree-sphere.ts rnCastSphere.

    python sphere_world_emu.py web/src/lib/navgen/rn-query/sphere-world.vectors.json

The result vector: count +0x00, records +0x08 (0x48 bytes each, as trace_shape_emu.py reads one), capacity +0x10,
flags +0x14 (0x80000000: an external buffer, 128 records). Query shape: centre +0x00, radius +0x0c, type byte +0x28.
The collision filter is hooked to pass, as in trace_shape_emu.py.
"""
import json, random, struct, sys
from rn_emu import Emu, f32, amd_rsqrt
from unicorn import UC_HOOK_CODE
import trace_shape_emu as T

R = random.Random(202612191)
T.R = R


def cases():
    out = []
    for i in range(120):
        shapes = [T.shape_case(k) for k in range(R.randint(1, 6))]
        tgt = R.choice(shapes)["com"]
        start = T.v3(-25, 25)
        d = [f32(t - s + R.uniform(-1.5, 1.5)) for t, s in zip(tgt, start)]
        k = R.choice([1.0, 1.4, 2.0, 0.7])
        r = f32(R.choice([0.1, 0.1, 0.5, 2.0, 1e-6, 0.0, 5e-7]))
        c = {"shapes": shapes, "start": start, "delta": [f32(x * k) for x in d], "other": i % 7 == 3,
             "radius": r, "type": 0 if i % 11 == 4 else 1, "center": T.v3(-0.5, 0.5) if i % 5 == 2 else [0, 0, 0]}
        if i % 10 == 9:
            c["delta"] = [f32(x * 4000) for x in c["delta"]]
        out.append(c)
    return out


def run(e, c):
    e.reset()
    for init in (0x1800010b0, 0x180001bf0, 0x180001c00):  # the static initialisers of the constants the casts read
        e.call(init)
    mc = e.putf(T.MAXCOORD)
    e.u.mem_write(T.MAXCOORD_PTR, struct.pack("<Q", mc))
    leaves = [(s, T.put_shape(e, s, i)) for i, s in enumerate(c["shapes"])]
    trees = [(leaves, 1)] + ([(leaves, 2)] if c["other"] else [])
    tdata, layout = b"", []
    for lv, mask in trees:
        np, nodes = T.build_tree(e, lv)
        tdata += struct.pack("<i20xQ48xB7x", 0 if lv else -1, np, mask)
        layout.append({"mask": mask, "nodes": nodes})
    world = e.put(b"\0" * 0x900)
    bp = e.put(tdata.ljust(0x270, b"\0"))
    e.u.mem_write(bp + 0x268, struct.pack("<i", len(trees)))
    e.u.mem_write(world + 0x110, struct.pack("<Q", bp))
    buf = e.put(b"\0" * (0x48 * 128))
    res = e.put(struct.pack("<iiQiI", 0, 0, buf, 128, 0x80000000))
    q = e.put(b"\0" * 0x2f + b"\x01" + b"\0" * 8)
    shp = e.put(struct.pack("<4f24xB3x", *c["center"], c["radius"], c["type"]))
    e.call(0x1801f4e40, (world, res, shp, e.putf(*c["start"])), stack=[e.putf(*c["delta"]), q])
    n = struct.unpack("<i", e.read(res, 4))[0]
    recs = []
    for k in range(n):
        b = e.read(buf + 0x48 * k, 0x48)
        body, user = struct.unpack("<QQ", b[:0x10])
        recs.append({"body": body, "user": user, "point": list(struct.unpack("<3f", b[0x10:0x1c])),
                     "normal": list(struct.unpack("<3f", b[0x1c:0x28])), "surface": struct.unpack("<Q", b[0x28:0x30])[0],
                     "planeDist": struct.unpack("<f", b[0x30:0x34])[0], "fraction": struct.unpack("<f", b[0x34:0x38])[0],
                     "feature": list(struct.unpack("<2i", b[0x38:0x40])), "solid": bool(b[0x40])})
    c["trees"] = layout
    return recs


if __name__ == "__main__":
    e = Emu(rsqrt=amd_rsqrt(), dpps=True)
    e.u.hook_add(UC_HOOK_CODE, T.filter_pass, begin=T.FILTER, end=T.FILTER)
    out = []
    for c in cases():
        out.append({"case": c, "expect": run(e, c)})
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
    print(len(out), "cases,", sum(len(o["expect"]) for o in out), "records")

"""IVPhysics2World vf 0x580's shape sweep, CRnWorld 0x180202b00 with a type-4 shape (a point set; 0x180201b00 ->
0x1802023d0 -> broadphase 0x1801dea00 -> leaf 0x1801ecb30 -> 0x1801e23b0 -> 0x1801ebc00 / mesh 0x1801ee7b0 with
0x18024a4a0 / 0x18024b230), run in unicorn on small seeded worlds: the expected outputs of
web/src/lib/navgen/rn-query/sweep-world.ts.

    python sweep_world_emu.py web/src/lib/navgen/rn-query/sweep-world.vectors.json.gz

The world, bodies and shapes are laid out as trace_shape_emu.py does, plus the shape class int at +0x18 (sphere 0,
capsule 1, hull 2, mesh 3) and a hull's bounds (+0x14 / +0x20) and flags (+0xa0; 3 = a box). The swept points are
either a 16-sided cylinder (as AddJumps sweeps) or a box's corners; the transforms carry the identity rotation or a
random one. The collision filter 0x1802facf0 is hooked to return 1 (query-filter.ts is tested on its own). dpps is
summed as the hardware does (rn_emu dpps hook).
"""
import gzip, json, math, random, struct, sys
from rn_emu import Emu, f32, amd_rsqrt
from unicorn import UC_HOOK_CODE
from trace_shape_emu import shape_case, put_shape, build_tree, filter_pass, quat, FILTER, MAXCOORD, MAXCOORD_PTR
import trace_shape_emu

R = random.Random(202612180)
trace_shape_emu.R = R
TYPE = {"sphere": 0, "capsule": 1, "hull": 2, "mesh": 3}


def v3(a, b):
    return [f32(R.uniform(a, b)) for _ in range(3)]


def query_points():
    if R.random() < 0.6:  # a cylinder like AddJumps' (radius r, from z0 to z1)
        r, z0 = f32(R.choice([0.5, 1.0, 1.6])), f32(R.uniform(0, 1))
        z1 = f32(z0 + R.uniform(0.5, 3))
        pts = []
        for i in range(16):
            a = i * math.pi / 8
            pts += [f32(r * math.cos(a)), f32(r * math.sin(a)), z0, f32(r * math.cos(a)), f32(r * math.sin(a)), z1]
        return pts
    h = v3(0.2, 1.2)
    return [f32(s * h[k]) for c in range(8) for k, s in enumerate(((-1) ** (c & 1), (-1) ** (c >> 1 & 1),
                                                                      (-1) ** (c >> 2 & 1)))]


def cases():
    out = []
    for i in range(120):
        shapes = [shape_case(k) for k in range(R.randint(1, 5))]
        for s in shapes:
            if s["kind"] == "hull":
                h = s["pts"][0] if s["pts"][0] > 0 else -s["pts"][0]
                s["box"] = R.random() < 0.5
                s["min"], s["max"] = [f32(-h)] * 3, [f32(h)] * 3
        tgt = R.choice(shapes)["com"]
        a = v3(-14, 14)
        b = [f32(t + R.uniform(-2, 2)) for t in tgt] if R.random() < 0.8 else v3(-14, 14)
        if i % 9 == 4:
            b = [f32(x + R.uniform(-0.5, 0.5)) for x in a]  # short sweeps
        qa = [0.0, 0.0, 0.0, 1.0] if R.random() < 0.6 else quat()
        qb = qa if R.random() < 0.7 else quat()
        c = {"shapes": shapes, "a": a, "qa": qa, "b": b, "qb": qb, "pts": query_points(), "other": i % 7 == 3,
             "objectSet": R.choice([1, 1, 1, 3, 0xf, 2]), "flag": 1 if i % 11 == 5 else 0}
        out.append(c)
    return out


def run(e, c):
    e.reset()
    e.u.mem_write(MAXCOORD_PTR, struct.pack("<Q", e.putf(MAXCOORD)))
    leaves = []
    for i, s in enumerate(c["shapes"]):
        sh = put_shape(e, s, i)
        e.u.mem_write(sh + 0x18, struct.pack("<i", TYPE[s["kind"]]))
        if s["kind"] == "hull":
            hull = struct.unpack("<Q", e.read(sh + 0xc0, 8))[0]
            e.u.mem_write(hull + 0x14, struct.pack("<6f", *s["min"], *s["max"]))
            e.u.mem_write(hull + 0xa0, struct.pack("<I", 3 if s["box"] else 0))
        leaves.append((s, sh))
    trees = [(leaves, 1)] + ([(leaves, 2)] if c["other"] else [])
    tdata, layout = b"", []
    for lv, mask in trees:
        np, nodes = build_tree(e, lv)
        tdata += struct.pack("<i20xQ48xB7x", 0 if lv else -1, np, mask)
        layout.append({"mask": mask, "nodes": nodes})
    world = e.put(b"\0" * 0x900)
    bp = e.put(tdata.ljust(0x270, b"\0"))
    e.u.mem_write(bp + 0x268, struct.pack("<i", len(trees)))
    e.u.mem_write(world + 0x110, struct.pack("<Q", bp))
    res = e.put(b"\xcc" * 0x20)
    q = e.put(b"\0" * 0x2f + bytes([c["objectSet"]]) + b"\0" * 8)
    pts = c["pts"]
    shape = e.put(struct.pack("<24xQi4xB3x", e.putf(*pts), len(pts) // 3, 4))
    xa = e.put(struct.pack("<4f4f", *c["a"], 1.0, *c["qa"]))
    xb = e.put(struct.pack("<4f4f", *c["b"], 1.0, *c["qb"]))
    e.call(0x180202b00, (world, res, xa, xb), stack=[shape, q, c["flag"]])
    body, user, fr, f0, f1 = struct.unpack("<QQf2i", e.read(res, 0x1c))
    c["trees"] = layout
    return {"body": body, "user": user, "fraction": fr, "feature": [f0, f1]}


if __name__ == "__main__":
    e = Emu(rsqrt=amd_rsqrt(), dpps=True)
    e.u.hook_add(UC_HOOK_CODE, filter_pass, begin=FILTER, end=FILTER)
    cs = cases()
    out = []
    for k, c in enumerate(cs):
        out.append({"case": c, "expect": run(e, c)})
        print(k, out[-1]["expect"], file=sys.stderr, flush=True)
    data = json.dumps(out, separators=(",", ":")).encode()
    open(sys.argv[1], "wb").write(gzip.compress(data, mtime=0) if sys.argv[1].endswith(".gz") else data)
    print(len(out), "cases,", sum(o["expect"]["fraction"] < 1 for o in out), "hits")

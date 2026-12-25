"""CRnWorld::TraceShape (vphysics2.dll 20261124 0x1801f5080) run in unicorn on small seeded worlds: the expected
outputs of web/src/lib/navgen/rn-query/trace-shape.ts for query shapes type 0 (a ray, 0x1801f4ad0 -> walk 0x1801d8580
-> shape vf 0x10 -> 0x1801c7c70) and type 2 (a box, 0x1801f29e0 -> walk 0x1801d64a0 -> shape vf 0x40).

    python trace_shape_emu.py web/src/lib/navgen/rn-query/trace-shape.vectors.json

Layouts written here (read in those functions): world +0x110 the broadphase, holding its trees inline (0x58 bytes: root int +0x00, 0x30-byte nodes at
+0x18, object set byte +0x50) with the count at broadphase +0x268; world debug flags +0x8ac (0); node min +0x00, child1 +0x0c, max +0x10, child2
+0x1c, shape +0x28; shape vtable +0x00 (the class's own: sphere 0x1803e0f08, capsule 0x1803e1020, hull 0x1803e1130,
mesh 0x1803e0d50), body +0x10, own surface block +0x20 (its +0x28 = the surface), user +0x98; body motion type +0x54,
handle +0x78, centre-of-mass scale +0x88, local centre of mass +0xc8, centre of mass +0xfc, rotation +0x120; query
0x38 bytes, object set byte +0x2f; shape (0x2c bytes) point +0x00, type byte +0x28. tier0 g_flConfigMaxCoord is
read through the pointer at 0x1803cf360. The collision filter 0x1802facf0 (ported and tested on its own,
query-filter.ts) is hooked to return 1: every case's attributes pass it on the port's side too.
"""
import json, math, random, struct, sys
from rn_emu import Emu, f32, amd_rsqrt
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RIP, UC_X86_REG_RSP
from unicorn import UC_HOOK_CODE
from shape_cast_emu import hull_setup, mesh_setup
from shape_cast_cases import cube, mesh, CUBE_T, FLOOR_V, FLOOR_T

R = random.Random(202612162)
VT = {"sphere": 0x1803e0f08, "capsule": 0x1803e1020, "hull": 0x1803e1130, "mesh": 0x1803e0d50}
MAXCOORD_PTR = 0x1803cf360
FILTER = 0x1802facf0
MAXCOORD = 16384.0


def v3(a, b):
    return [f32(R.uniform(a, b)) for _ in range(3)]


def quat():
    q = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    return [f32(c / n) for c in q]  # x, y, z, w


def shape_case(i):
    kind = R.choice(("sphere", "capsule", "hull", "mesh"))
    s = {"kind": kind, "motion": 0 if R.random() < 0.85 else 1,
         "rotation": quat() if R.random() < 0.7 else [0.0, 0.0, 0.0, 1.0],
         "comScale": f32(R.choice([1.0, 1.0, 0.5, 2.0])), "localCom": v3(-1, 1), "com": v3(-8, 8)}
    if kind == "sphere":
        s.update(c=v3(-1, 1), r=f32(R.uniform(0.5, 3)))
    elif kind == "capsule":
        s.update(p0=v3(-2, 2), p1=v3(-2, 2), r=f32(R.uniform(0.3, 2)))
    elif kind == "hull":
        h = f32(R.uniform(0.5, 2.5))
        s.update(pts=cube(h), point=[0, 0, 0], scale=f32(R.choice([1, 2, 0.5])),
                 planes=[f32(x) for x in (1, 0, 0, h, -1, 0, 0, h, 0, 1, 0, h, 0, -1, 0, h, 0, 0, 1, h, 0, 0, -1, h)])
    else:
        closed = R.random() < 0.5
        s.update(mesh=mesh(cube(f32(R.uniform(1, 3))) if closed else FLOOR_V, CUBE_T if closed else FLOOR_T,
                           R.random() < 0.5, 1 if closed else 0, True),
                 scale=[1, 1, 1] if R.random() < 0.6 else v3(0.5, 1.5), scaled=False, nmat=R.choice([0, 2]))
    return s


def cases():
    out = []
    for i in range(80):
        shapes = [shape_case(k) for k in range(R.randint(1, 6))]
        tgt = R.choice(shapes)["com"]
        start = v3(-25, 25)
        d = [f32(t - s + R.uniform(-1.5, 1.5)) for t, s in zip(tgt, start)]
        k = R.choice([1.0, 1.4, 2.0, 0.7])
        c = {"shapes": shapes, "start": start, "delta": [f32(x * k) for x in d],
             "other": i % 7 == 3}  # a second tree (object set byte 2) the query does not select
        if i % 2 == 0:
            c["shape"] = {"type": 0, "center": v3(-1, 1), "radius": f32(R.uniform(0, 2))}
        else:
            lo = v3(-2, 0)
            c["shape"] = {"type": 2, "min": lo, "max": [f32(x + R.uniform(0.1, 3)) for x in lo]}
        if i % 10 == 9:  # a cast longer than the world: clipped (0x1801c4370) and the fraction mapped back
            c["delta"] = [f32(x * 4000) for x in c["delta"]]
        out.append(c)
    return out


def leaf_box(s):
    r = 6.0 * max(1.0, s["comScale"]) * (2 if s["kind"] == "mesh" else 1) + 2
    return [f32(x - r) for x in s["com"]], [f32(x + r) for x in s["com"]]


def build_tree(e, shapes):
    """A balanced tree over the leaves (split in halves), nodes appended in walk order."""
    nodes = []

    def node(lo, hi):
        i = len(nodes)
        nodes.append(None)
        if hi - lo == 1:
            mn, mx = leaf_box(shapes[lo][0])
            nodes[i] = (mn, -1, mx, -1, shapes[lo][1], lo)
        else:
            mid = (lo + hi) // 2
            a = node(lo, mid)
            b = node(mid, hi)
            mn = [min(nodes[a][0][k], nodes[b][0][k]) for k in range(3)]
            mx = [max(nodes[a][2][k], nodes[b][2][k]) for k in range(3)]
            nodes[i] = (mn, a, mx, b, 0, -1)
        return i
    if shapes:
        node(0, len(shapes))
    data = b"".join(struct.pack("<3fi3fi8xQ", *n[0], n[1], *n[2], n[3], n[4]) for n in nodes)
    return (e.put(data) if data else 0), [list(n[:4]) + [n[5]] for n in nodes]


def put_shape(e, s, idx):
    sh = e.put(b"\0" * 0x100)
    body = e.put(b"\0" * 0x140)
    e.u.mem_write(sh, struct.pack("<Q", VT[s["kind"]]))
    e.u.mem_write(sh + 0x10, struct.pack("<Q", body))
    e.u.mem_write(sh + 0x48, struct.pack("<Q", 200 + idx))  # own surface block +0x20, its +0x28
    e.u.mem_write(sh + 0x98, struct.pack("<Q", 100 + idx))
    if s["kind"] == "sphere":
        e.u.mem_write(sh + 0xb8, struct.pack("<4f", *s["c"], s["r"]))
    elif s["kind"] == "capsule":
        e.u.mem_write(sh + 0xb8, struct.pack("<7f", *s["p0"], *s["p1"], s["r"]))
    elif s["kind"] == "hull":
        hull_setup(e, sh, s)
    else:
        mesh_setup(e, sh, s)
        for k in range(s["nmat"]):
            e.u.mem_write(e.mat_tab + 0x30 * k + 0x28, struct.pack("<Q", 300 + 10 * idx + k))
    e.u.mem_write(body + 0x54, struct.pack("<i", s["motion"]))
    e.u.mem_write(body + 0x78, struct.pack("<Q", 1 + idx))
    e.u.mem_write(body + 0x88, struct.pack("<f", s["comScale"]))
    e.u.mem_write(body + 0xc8, struct.pack("<3f", *s["localCom"]))
    e.u.mem_write(body + 0xfc, struct.pack("<3f", *s["com"]))
    e.u.mem_write(body + 0x120, struct.pack("<4f", *s["rotation"]))
    return sh


def filter_pass(uc, addr, size, _):
    sp = uc.reg_read(UC_X86_REG_RSP)
    ret = struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0]
    uc.reg_write(UC_X86_REG_RAX, 1)
    uc.reg_write(UC_X86_REG_RSP, sp + 8)
    uc.reg_write(UC_X86_REG_RIP, ret)


def run(e, c):
    e.reset()
    mc = e.putf(MAXCOORD)
    e.u.mem_write(MAXCOORD_PTR, struct.pack("<Q", mc))
    leaves = [(s, put_shape(e, s, i)) for i, s in enumerate(c["shapes"])]
    trees = [(leaves, 1)]
    if c["other"]:
        trees.append((leaves, 2))
    tdata = b""
    layout = []
    for lv, mask in trees:
        np, nodes = build_tree(e, lv)
        tdata += struct.pack("<i20xQ48xB7x", 0 if lv else -1, np, mask)
        layout.append({"mask": mask, "nodes": nodes})
    world = e.put(b"\0" * 0x900)
    bp = e.put(tdata.ljust(0x270, b"\0"))  # the broadphase: trees inline, count +0x268
    e.u.mem_write(bp + 0x268, struct.pack("<i", len(trees)))
    e.u.mem_write(world + 0x110, struct.pack("<Q", bp))
    res = e.put(struct.pack("<QQ3f3fQff2i?7x", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1.0, -1, -1, False))
    q = e.put(b"\0" * 0x2f + b"\x01" + b"\0" * 8)
    sh = c["shape"]
    if sh["type"] == 0:
        shp = e.put(struct.pack("<4f24xB3x", *sh["center"], sh["radius"], 0))
    else:
        shp = e.put(struct.pack("<6f16xB3x", *sh["min"], *sh["max"], 2))
    r = e.call(0x1801f5080, (world, res, shp, e.putf(*c["start"])), stack=[e.putf(*c["delta"]), q]) & 0xff
    b = e.read(res, 0x48)
    body, user = struct.unpack("<QQ", b[:0x10])
    px, py, pz, nx, ny, nz = struct.unpack("<6f", b[0x10:0x28])
    surf, = struct.unpack("<Q", b[0x28:0x30])
    pd, fr, f0, f1 = struct.unpack("<ff2i", b[0x30:0x40])
    c["trees"] = layout
    return {"hit": bool(r), "body": body, "user": user, "point": [px, py, pz], "normal": [nx, ny, nz],
            "surface": surf, "planeDist": pd, "fraction": fr, "feature": [f0, f1], "solid": bool(b[0x40])}


if __name__ == "__main__":
    e = Emu(rsqrt=amd_rsqrt())
    e.u.hook_add(UC_HOOK_CODE, filter_pass, begin=FILTER, end=FILTER)
    cs = cases()
    out = [{"case": c, "expect": run(e, c)} for c in cs]
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
    hits = sum(o["expect"]["hit"] for o in out)
    print(len(out), "cases,", hits, "hits")

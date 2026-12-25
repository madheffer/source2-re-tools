"""The Rubikon broadphase build run in unicorn (vphysics2.dll 20261124): the expected outputs of
web/src/lib/navgen/rn-query/rn-broadphase.ts, rn-broadphase-rotate.ts and rn-shape-aabb.ts.

    python broadphase_emu.py web/src/lib/navgen/rn-query/rn-broadphase.vectors.json.gz

trees: boxes inserted one after another with the leaf create 0x180334130(tree, aabb, shape, flag, margin) (insert
0x180334b50, best sibling 0x180334330, refit 0x180333fd0, rotate 0x180336000) into a tree struct with room for every
node (+0x00 root, +0x04 proxies, +0x08 nodes, +0x0c capacity, +0x10 free, +0x18 nodes; the free list linked 0..n-1,
which is the order the grow 0x180335f20 hands nodes out in when nothing was freed). The file holds the root and every
node (min, child1, max, child2, parent, +0x24, shape id).
hull / mesh: the shape bounds vf 0x80 (0x180250100 hull shape: +0xb8 scale, +0xc0 CRnHull with bounds at +0x14;
0x180241b10 mesh shape: +0x10 body (+0x54 motion type), +0xb8 scale vec3, +0xc8 CRnMesh: bounds +0x00 / +0x0c,
vertex count +0x30, vertices +0x38). The FLT_MAX seeds DAT_18055e8f0 / e900 are written as the static init
0x180001120 writes them.
matrix: CRnBody::AddShape 0x1801b9650 on a body with +0x249 bit 0 set, stopped at its call to 0x180256510; the file
holds the matrix it passes.
"""
import json, math, random, struct, sys
from rn_emu import Emu, f32, fbits, bitsf
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RDX

R = random.Random(20261218)
LEAF, HULL_AABB, MESH_AABB, ADD_SHAPE, ADD_CALL = 0x180334130, 0x180250100, 0x180241b10, 0x1801b9650, 0x1801b992d
FMAX = 3.4028234663852886e38
NNODES = 2048


def box(c, s):
    return [f32(c[k] - s[k]) for k in range(3)] + [f32(c[k] + s[k]) for k in range(3)]


def tree_cases():
    out = []
    for i in range(60):
        n = R.choice([1, 2, 3, 5, 8, 13, 30, 64, 150, 400])
        margin = R.choice([0.0, 4.0, f32(0.04)])
        spread = R.choice([10, 100, 1000, 8000])
        boxes = []
        for j in range(n):
            if i % 7 == 3 and j % 3 == 1 and boxes:
                boxes.append(list(boxes[-1]))  # equal boxes: the centre tiebreak
                continue
            c = [R.uniform(-spread, spread) for _ in range(3)]
            if i % 5 == 2:
                c = [round(x / 64) * 64 for x in c]  # grid-aligned, equal costs
            s = [R.choice([0, 0.5, 1, 16, 64, 300]) * R.random() + (0.0625 if i % 4 else 0) for _ in range(3)]
            boxes.append(box(c, s))
        if i % 11 == 0 and boxes:
            boxes[0] = [-0.0, -0.0, -0.0, 0.0, 0.0, 0.0]  # signed zeros
        out.append({"margin": margin, "boxes": boxes, "flags": [R.choice([0, 0, 1]) for _ in boxes]})
    return out


def run_tree(e, c):
    nodes = e.malloc(NNODES * 0x30)
    for k in range(NNODES):
        e.u.mem_write(nodes + k * 0x30, struct.pack("<i", k + 1 if k + 1 < NNODES else -1))
    t = e.put(struct.pack("<iiiiiiQ", -1, 0, 0, NNODES, 0, 0, nodes) + bytes(0x40))
    for j, (b, fl) in enumerate(zip(c["boxes"], c["flags"])):
        a = e.putf(*b)
        e.call(LEAF, (t, a, 0x1000 + j, fl), stack=[("f", c["margin"])])
    root, prox, cnt = struct.unpack("<iii", e.read(t, 12))
    out = []
    for k in range(cnt):
        raw = e.read(nodes + k * 0x30, 0x30)
        mn = list(struct.unpack("<3f", raw[0:12])); c1 = struct.unpack("<i", raw[12:16])[0]
        mx = list(struct.unpack("<3f", raw[16:28])); c2, par, h = struct.unpack("<iiI", raw[28:40])
        sh = struct.unpack("<Q", raw[40:48])[0]
        out.append({"min": mn, "c1": c1, "max": mx, "c2": c2, "parent": par, "h": h, "shape": sh})
    return {"root": root, "proxies": prox, "nodes": out}


def rot():
    q = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    return [f32(c / n) for c in q]  # x, y, z, w


def quat_matrix(x, y, z, w, t):
    return [f32(v) for v in (1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y),
                             2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x),
                             2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y))] + t


def aabb_cases():
    out = []
    for i in range(80):
        t = [f32(R.uniform(-3000, 3000)) for _ in range(3)]
        m = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0] + t if i % 4 == 0 else quat_matrix(*rot(), t)
        mn = [f32(R.uniform(-200, 0)) for _ in range(3)]
        mx = [f32(mn[k] + R.uniform(0, 300)) for k in range(3)]
        nv = R.choice([1, 3, 8, 40])
        verts = [f32(R.uniform(mn[k % 3], mx[k % 3])) for k in range(3 * nv)]
        scale = R.choice([1.0, 1.0, f32(2.5), f32(0.3)])
        svec = [1.0, 1.0, 1.0] if i % 3 else [f32(R.uniform(0.2, 3)) for _ in range(3)]
        out.append({"m": m, "min": mn, "max": mx, "verts": verts, "scale": scale, "svec": svec,
                    "motion": 0 if i % 5 else 1})
    return out


def run_hull(e, c):
    hull = e.put(bytes(0x14) + struct.pack("<6f", *(c["min"] + c["max"])) + bytes(0x40))
    sh = e.put(bytes(0xb8) + struct.pack("<fIQ", c["scale"], 0, hull) + bytes(0x40))
    o = e.malloc(0x20)
    e.call(HULL_AABB, (sh, o, e.putf(*c["m"])))
    return e.readf(o, 6)


def run_mesh(e, c):
    e.u.mem_write(0x18055e8f0, struct.pack("<6f", FMAX, FMAX, FMAX, -FMAX, -FMAX, -FMAX))
    verts = e.putf(*c["verts"])
    mesh = e.put(struct.pack("<6f", *(c["min"] + c["max"])) + bytes(0x18) + struct.pack("<iiQ", len(c["verts"]) // 3,
                                                                                         0, verts) + bytes(0x40))
    body = e.put(bytes(0x54) + struct.pack("<i", c["motion"]) + bytes(0x40))
    sh = e.put(bytes(0x10) + struct.pack("<Q", body) + bytes(0xa0) + struct.pack("<3fIQ", *c["svec"], 0, mesh)
               + bytes(0x40))
    o = e.malloc(0x20)
    e.call(MESH_AABB, (sh, o, e.putf(*c["m"])))
    return e.readf(o, 6)


def body_cases():
    out = []
    for i in range(40):
        q = rot() if i % 3 else [0.0, 0.0, 0.0, 1.0]
        com = [f32(R.uniform(-4000, 4000)) for _ in range(3)]
        lc = [0.0, 0.0, 0.0] if i % 2 else [f32(R.uniform(-30, 30)) for _ in range(3)]
        out.append({"q": q, "com": com, "lc": lc, "s": R.choice([1.0, f32(1.7), f32(0.5)])})
    return out


def run_body(e, c):
    got = {}

    def hook(uc, addr, size, _):
        if addr == ADD_CALL:
            got["m"] = list(struct.unpack("<12f", bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 48))))
            uc.emu_stop()
    h = e.u.hook_add(UC_HOOK_CODE, hook, begin=ADD_CALL, end=ADD_CALL)
    b = bytearray(0x260)
    struct.pack_into("<ii", b, 0x60, 0, 1)
    struct.pack_into("<f", b, 0x88, c["s"])
    struct.pack_into("<3f", b, 0xc8, *c["lc"])
    struct.pack_into("<3f", b, 0xfc, *c["com"])
    struct.pack_into("<4f", b, 0x120, *c["q"])
    b[0x249] = 0x3f
    struct.pack_into("<Q", b, 0x58, e.put(bytes(0x400)))  # world (+0x110 broadphase read for the call)
    body = e.put(b)
    sh = e.put(bytes(0x110))
    try:
        e.call(ADD_SHAPE, (body, sh, 0))
    finally:
        e.u.hook_del(h)
    return got["m"]


def main(path):
    e = Emu()
    res = {"trees": [], "hull": [], "mesh": [], "body": []}
    for c in tree_cases():
        e.reset()
        res["trees"].append({"case": c, "out": run_tree(e, c)})
    for c in aabb_cases():
        e.reset()
        res["hull"].append({"case": c, "out": run_hull(e, c)})
        e.reset()
        res["mesh"].append({"case": c, "out": run_mesh(e, c)})
    for c in body_cases():
        e.reset()
        res["body"].append({"case": c, "out": run_body(e, c)})
    import gzip
    with gzip.open(path, "wt", compresslevel=9) as fh:
        json.dump(res, fh, separators=(",", ":"))
    print("trees", len(res["trees"]), "aabbs", len(res["hull"]), "bodies", len(res["body"]))


if __name__ == "__main__":
    main(sys.argv[1])

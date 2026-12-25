"""vphysics2.dll 20261124 hull-simplifier quadric pass 0x1803b7d40 run in unicorn; dumps
web/src/lib/rnbuild/qem.vectors.json for qem.test.ts.

Meshes: quickhull builders turned into meshutils meshes by 0x18038d220 (fans 0x180386c70), checked against the port's
builderMesh too; UV spheres, cylinders (8..120 sides), noisy blobs, open height fields (boundary edges) and lattice
meshes with ties. Each runs 0x1803b7d40(out, mesh, params, null) with the params 0x180396180 builds (minEdge², 2.0,
1.0, maxVertices, 0x55, 4, 4) and some others; the output mesh is compared whole.

    python qem_cases.py <out.json>
"""
import json, math, random, struct, sys
from rb_emu import RbEmu, f32
from qh_cases import clouds, dump
from qh_cases import CTOR, CONSTRUCT

QEM, MESH_INIT, BUILDER_MESH = 0x1803b7d40, 0x180382ee0, 0x18038d220


def uv_sphere(rings, segs, r, o, R=None, noise=0.0):
    v = [(0, 0, r)]
    for i in range(1, rings):
        th = math.pi * i / rings
        for j in range(segs):
            ph = 2 * math.pi * j / segs
            m = r * (1 + (R.uniform(-noise, noise) if R else 0))
            v.append((m * math.sin(th) * math.cos(ph), m * math.sin(th) * math.sin(ph), m * math.cos(th)))
    v.append((0, 0, -r))
    t = []
    for j in range(segs):
        t.append((0, 1 + j, 1 + (j + 1) % segs))
    for i in range(rings - 2):
        for j in range(segs):
            a, b = 1 + i * segs + j, 1 + i * segs + (j + 1) % segs
            c, d = a + segs, b + segs
            t += [(a, c, d), (a, d, b)]
    last = len(v) - 1
    base = 1 + (rings - 2) * segs
    for j in range(segs):
        t.append((last, base + (j + 1) % segs, base + j))
    return [tuple(f32(o[k] + p[k]) for k in range(3)) for p in v], t


def cylinder(sides, r, h, o):
    v = []
    for i in range(sides):
        a = 2 * math.pi * i / sides
        v += [(r * math.cos(a), r * math.sin(a), 0), (r * math.cos(a), r * math.sin(a), h)]
    t = []
    for i in range(sides):
        a, b, c, d = 2 * i, 2 * ((i + 1) % sides), 2 * i + 1, 2 * ((i + 1) % sides) + 1
        t += [(a, b, d), (a, d, c)]
    for i in range(1, sides - 1):  # caps as fans from the first vertex
        t.append((0, 2 * (i + 1), 2 * i))
        t.append((1, 2 * i + 1, 2 * (i + 1) + 1))
    return [tuple(f32(o[k] + p[k]) for k in range(3)) for p in v], t


def heightfield(n, s, R, lattice=False):
    v, t = [], []
    for i in range(n):
        for j in range(n):
            z = R.randint(0, 2) * s / 4 if lattice else R.uniform(-s, s) * 0.2
            v.append((f32(i * s), f32(j * s), f32(z)))
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j, (i + 1) * n + j + 1
            t += [(a, c, d), (a, d, b)]
    return v, t


def meshes():
    R = random.Random(41)
    out = []
    for k, (rg, sg, r) in enumerate([(6, 8, 50), (10, 16, 300), (16, 24, 2.5), (20, 40, 1000)]):
        out.append(("sphere%d" % k,) + uv_sphere(rg, sg, r, (R.uniform(-500, 500), 0, 7)))
    for k, (rg, sg, r, nz) in enumerate([(8, 12, 64, 0.1), (12, 20, 128, 0.3), (5, 7, 16, 0.5)]):
        out.append(("blob%d" % k,) + uv_sphere(rg, sg, r, (0, 0, 0), R, nz))
    for k, (sd, r, h) in enumerate([(8, 24, 64), (32, 40, 60), (71, 64, 128), (96, 300, 50), (120, 16, 400)]):
        out.append(("cyl%d" % k,) + cylinder(sd, r, h, (100 * k, -40, 3)))
    for k, (n, s, lat) in enumerate([(5, 16, False), (8, 32, True), (11, 4, False)]):
        out.append(("field%d" % k,) + heightfield(n, s, R, lat))
    return out


def params(R, k, nv):
    if k == 0:
        return [0.0, 2.0, 1.0, 256, 0x55, 4, 4]
    if k == 1:
        return [f32(R.choice([1.0, 4.0, 64.0, 900.0]) ** 2), 2.0, 1.0, R.choice([8, 16, 32, 64]), 0x55, 4, 4]
    return [f32(R.uniform(0, 50) ** 2), f32(R.choice([2.0, 1.0, 0.5])), f32(R.choice([1.0, 0.5])),
            R.randint(4, max(5, nv)), R.randint(4, 120), R.randint(3, 6), R.randint(3, 6)]


def put_mesh(e, verts, tris):
    m = e.malloc(0x1a0)
    e.u.mem_write(m, bytes(0x1a0))
    e.call(MESH_INIT, m, len(verts), 3 * len(tris), 3, 0, 0)
    e.u.mem_write(e.u64(m), struct.pack("<%df" % (3 * len(verts)), *[c for p in verts for c in p]))
    e.u.mem_write(e.u64(m + 0x10), struct.pack("<%di" % (3 * len(tris)), *[i for t in tris for i in t]))
    return m


def read_mesh(e, m):
    nv, ni = e.i32(m + 0x18), e.i32(m + 0x24)
    if nv == 0 and ni == 0:
        return {"nv": 0, "stride": e.i32(m + 0x1c), "verts": [], "idx": []}
    return {"nv": nv, "stride": e.i32(m + 0x1c), "verts": e.fs(e.u64(m), nv * e.i32(m + 0x1c)),
            "idx": list(struct.unpack("<%di" % ni, e.read(e.u64(m + 0x10), 4 * ni)))}


def run_qem(e, m, prm):
    out = e.malloc(0x1a0)
    e.u.mem_write(out, bytes(0x1a0))
    pp = e.put(struct.pack("<fffiiii", *prm))
    e.call(QEM, out, m, pp, 0)
    return read_mesh(e, out)


def run():
    e = RbEmu()
    R = random.Random(5)
    res = {"builders": [], "meshes": []}
    for name, pts, tol, rel in clouds():  # builder -> mesh, then the pass on it
        e.reset()
        b = e.malloc(0x170)
        e.call(CTOR, b)
        e.call(CONSTRUCT, b, len(pts) // 3, e.putf(pts), ("f", tol), rel)
        m = e.malloc(0x1a0)
        e.u.mem_write(m, bytes(0x1a0))
        e.call(BUILDER_MESH, b, m)
        mesh = read_mesh(e, m)
        runs = []
        for k in range(3):
            prm = params(R, k, mesh["nv"])
            runs.append({"params": prm, "out": run_qem(e, m, prm)})
        res["builders"].append({"name": name, "points": pts, "weldTol": f32(tol), "relWeld": rel,
                                "hull": dump(e, b), "mesh": mesh, "runs": runs})
        print(name, mesh["nv"], "v", [r["out"]["nv"] for r in runs], file=sys.stderr)
    for name, verts, tris in meshes():
        for k in range(3):
            e.reset()
            m = put_mesh(e, verts, tris)
            prm = params(R, k, len(verts))
            o = run_qem(e, m, prm)
            res["meshes"].append({"name": "%s_%d" % (name, k), "verts": [c for p in verts for c in p],
                                  "idx": [i for t in tris for i in t], "params": prm, "out": o})
            print(name, k, len(verts), "->", o["nv"], "v", len(o["idx"]) // 3, "t", file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

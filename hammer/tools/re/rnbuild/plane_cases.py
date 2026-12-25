"""vphysics2.dll 20261124 hull simplifier method 0 run in unicorn: a quickhull (0x1803c3440 + 0x1803c5650, validated)
through the plane hull 0x180396330(hull, params, null) and through the whole method 0x180396180(params, hull); each
result dumped (qh_cases.dump) or null. For the dual agglomerator alone, its ctor 0x180387a50 and the plane selection
0x18038c8e0 at params.maxFaces: node count, MergeVertices failures, the planes. Expected values for
web/src/lib/rnbuild/plane-hull.test.ts.

    python plane_cases.py <out.json>
"""
import json, math, random, struct, sys
from rb_emu import RbEmu, f32
from qh_cases import clouds, dump

CTOR, CONSTRUCT, VALIDATE = 0x1803c3440, 0x1803c5650, 0x1803c6300
PLANE_HULL, METHOD0 = 0x180396330, 0x180396180
AGG_CTOR, SELECT, TANF = 0x180387a50, 0x18038c8e0, None


def pack(p):
    return struct.pack("<ffiiiiiBBBBffff", p["angle"], p["minEdge"], p["maxFaces"], p["maxHalfEdges"],
                       p["maxVertices"], 0, 0, 1, p["relativeWeld"], 0, 0, 0.0, 1.0, f32(0.01), 0.0)


def sphere(R, n, r, o=(0, 0, 0)):
    pts = []
    for _ in range(n):
        z = R.uniform(-1, 1); t = R.uniform(0, 2 * math.pi); s = math.sqrt(1 - z * z)
        pts += [f32(o[0] + r * s * math.cos(t)), f32(o[1] + r * s * math.sin(t)), f32(o[2] + r * z)]
    return pts


def cylinder(sides, r, h, o=(0, 0, 0)):
    pts = []
    for i in range(sides):
        a = 2 * math.pi * i / sides
        for z in (0, h):
            pts += [f32(o[0] + r * math.cos(a)), f32(o[1] + r * math.sin(a)), f32(o[2] + z)]
    return pts


def cases():
    R = random.Random(41)
    out = [(n, p) for n, p, _, rel in clouds() if len(p) >= 12 and n not in ("flat", "three")]
    for k, (n, r) in enumerate([(60, 1), (200, 50), (500, 300), (1500, 64), (90, 4000)]):
        out.append(("sphere%d" % k, sphere(R, n, r, (R.uniform(-500, 500), 0, R.uniform(-50, 50)))))
    for k, (sides, r) in enumerate([(72, 30), (96, 200), (128, 16), (80, 1000)]):
        out.append(("cyl%d" % k, cylinder(sides, r, r * R.uniform(0.3, 3), (k * 100, -k * 50, 7))))
    for k in range(6):
        n = [30, 100, 400, 60, 250, 1000][k]
        s = [10, 100, 1000, 3, 64, 256][k]
        out.append(("cloud%d" % k, [f32(R.uniform(-s, s) * (1 + (i % 3))) for i in range(n * 3)]))
    return out


def params_for(R, k):
    base = {"angle": 5.0, "minEdge": 0.0, "maxFaces": 256, "maxHalfEdges": 256, "maxVertices": 256, "relativeWeld": 1}
    if k % 4 == 1:
        base.update(maxFaces=R.choice([8, 12, 20, 32]), maxHalfEdges=R.choice([40, 64, 100]),
                    maxVertices=R.choice([10, 16, 24]))
    elif k % 4 == 2:
        base.update(angle=R.choice([1.0, 10.0, 25.0, 45.0]), minEdge=R.choice([0.0, 0.5, 4.0]))
    elif k % 4 == 3:
        base.update(angle=R.choice([3.0, 15.0]), minEdge=R.choice([0.0, 1.0]), maxFaces=R.choice([6, 16, 48]),
                    maxHalfEdges=R.choice([24, 96, 256]), maxVertices=R.choice([8, 32, 256]), relativeWeld=R.choice([0, 1]))
    return base


def hull(e, pts):
    b = e.malloc(0x170)
    e.call(CTOR, b)
    e.call(CONSTRUCT, b, len(pts) // 3, e.putf(pts), ("f", 1.1920929e-5), 1)
    return b if e.call(VALIDATE, b) & 0xff else None


def run():
    e = RbEmu()
    res = []
    R = random.Random(5)
    for k, (name, pts) in enumerate(cases()):
        prm = params_for(R, k)
        d = {}
        e.reset()
        b = hull(e, pts)
        if b is None:
            continue
        r = e.call(PLANE_HULL, b, e.put(pack(prm)), 0)
        d["plane"] = dump(e, r) if r else None
        e.reset()
        b = hull(e, pts)
        r = e.call(METHOD0, e.put(pack(prm)), b)
        d["method0"] = dump(e, r) if r else None
        # the agglomerator alone (tan from the same V_tanf the plane hull calls)
        e.reset()
        b = hull(e, pts)
        tan = e.call_native_tanf(f32(prm["angle"] * f32(0.017453292)))
        ctx = e.malloc(0x400)
        e.u.mem_write(ctx, bytes(0x400))
        e.call(AGG_CTOR, ctx, b, ("f", tan))
        vec = e.malloc(0x20)
        e.u.mem_write(vec, bytes(0x20))
        e.call(SELECT, ctx, vec, prm["maxFaces"])
        n = e.i32(vec)
        d["agg"] = {"nodes": e.i32(ctx + 8), "fails": e.i32(ctx + 0x158),
                    "planes": [e.fs(e.u64(vec + 8) + 16 * i, 4) for i in range(n)]}
        res.append({"name": name, "points": pts, "params": prm, "out": d})
        print(name, len(pts) // 3, prm["maxFaces"], "->", d["plane"] and len(d["plane"]["faces"]),
              d["method0"] and len(d["method0"]["faces"]), d["agg"]["nodes"], d["agg"]["fails"], len(d["agg"]["planes"]),
              file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

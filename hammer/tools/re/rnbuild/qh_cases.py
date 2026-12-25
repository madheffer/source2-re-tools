"""vphysics2.dll 20261124 quickhull builder (0x1803c3440 ctor + 0x1803c5650 construct + 0x1803c6300 validate) run in
unicorn on a set of point clouds; dumps the builder mesh for web/src/lib/rnbuild/qh-construct.test.ts.

    python qh_cases.py <out.json>
"""
import json, math, random, struct, sys
from rb_emu import RbEmu, f32

CTOR, CONSTRUCT, VALIDATE = 0x1803c3440, 0x1803c5650, 0x1803c6300


def clouds():
    out = []
    R = random.Random(7)
    for k in range(6):  # random cubes of several sizes and offsets
        n = [8, 20, 50, 120, 300, 64][k]
        s = [1, 10, 100, 1000, 37.5, 4000][k]
        o = [0, 5, -300, 1200, 0, -9000][k]
        out.append(("cube%d" % k, [f32(o + R.uniform(-s, s)) for _ in range(n * 3)], 1.1920929e-5, 1))
    pts = []  # sphere
    for i in range(200):
        z = R.uniform(-1, 1); t = R.uniform(0, 2 * math.pi); r = math.sqrt(1 - z * z)
        pts += [f32(50 * r * math.cos(t)), f32(50 * r * math.sin(t)), f32(50 * z)]
    out.append(("sphere", pts, 1.1920929e-5, 1))
    pts = []  # cylinder, 16 sides: coplanar caps and quad sides (merges)
    for i in range(16):
        a = 2 * math.pi * i / 16
        for z in (0, 64):
            pts += [f32(24 * math.cos(a) + 100), f32(24 * math.sin(a) - 40), f32(z)]
    out.append(("cylinder", pts, 1.1920929e-5, 1))
    pts = []  # integer grid: many coplanar and collinear points
    for x in range(4):
        for y in range(3):
            for z in range(5):
                pts += [f32(x * 16), f32(y * 16), f32(z * 8)]
    out.append(("grid", pts, 1.1920929e-5, 1))
    pts = []  # box with near duplicates (weld)
    for c in range(8):
        for j in range(3):
            pts += [f32((c & 1) * 32 + R.uniform(-1e-3, 1e-3)), f32((c >> 1 & 1) * 48 + R.uniform(-1e-3, 1e-3)),
                    f32((c >> 2) * 16 + R.uniform(-1e-3, 1e-3))]
    out.append(("box_weld_abs", pts, 0.01, 0))
    out.append(("box_weld_rel", pts, 1e-4, 1))
    out.append(("flat", [f32(v) for i in range(10) for v in (R.uniform(-5, 5), R.uniform(-5, 5), 3)], 1.1920929e-5, 1))
    out.append(("three", [f32(v) for v in (0, 0, 0, 1, 0, 0, 0, 1, 0)], 1.1920929e-5, 1))
    pts = []  # rock-like: noisy sphere, large map coordinates
    for i in range(80):
        z = R.uniform(-1, 1); t = R.uniform(0, 2 * math.pi); r = math.sqrt(1 - z * z); m = R.uniform(90, 110)
        pts += [f32(-2304 + m * r * math.cos(t)), f32(1536 + m * r * math.sin(t)), f32(-128 + 0.6 * m * z)]
    out.append(("rock", pts, 1.1920929e-5, 1))
    return out


def dump(e, b):
    vs, vi = [], {}
    p = e.u64(b + 0x58 + 8)
    while p != b + 0x58:
        vi[p] = len(vs)
        vs.append({"p": e.fs(p + 0x14, 3), "mark": e.i32(p + 0x10)})
        p = e.u64(p + 8)
    faces = []
    p = e.u64(b + 0x90 + 8)
    while p != b + 0x90:
        loop, slots, e0 = [], [], e.u64(p + 0x10)
        x = e0
        pool = e.u64(b + 0x128)
        while True:
            loop.append(vi.get(e.u64(x + 0x10), -1))
            slots.append((x - pool) // 0x28)
            x = e.u64(x + 8)
            if x == e0:
                break
        faces.append({"loop": loop, "slots": slots, "n": e.fs(p + 0x2c, 3), "d": e.f(p + 0x38), "area": e.f(p + 0x1c),
                      "c": e.fs(p + 0x20, 3), "mark": e.i32(p + 0x18), "flipped": e.u8(p + 0x3c)})
        p = e.u64(p + 8)
    return {"tol": e.fs(b, 3), "interior": e.fs(b + 0x10, 3), "error": e.i32(b + 0x168), "vertices": vs,
            "faces": faces}


def run():
    e = RbEmu()
    res = []
    for name, pts, tol, rel in clouds():
        e.reset()
        n = len(pts) // 3
        b = e.malloc(0x170)
        e.call(CTOR, b)
        pp = e.putf(pts)
        e.call(CONSTRUCT, b, n, pp, ("f", tol), rel)
        d = dump(e, b)
        d["valid"] = e.call(VALIDATE, b) & 0xff
        d["errorAfter"] = e.i32(b + 0x168)
        res.append({"name": name, "points": pts, "weldTol": f32(tol), "relWeld": rel, "out": d})
        print(name, n, "->", len(d["vertices"]), "v", len(d["faces"]), "f", "err", d["error"], "valid", d["valid"],
              file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

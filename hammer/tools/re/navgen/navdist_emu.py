"""Run navsystem.dll 20261124's own GJK distance in unicorn for the port's vectors (nav-gjk.ts).

    python navdist_emu.py <out.json> <n> <seed>

Each case: two float point clouds; kind "gjk" calls 0x1800f09d0(out, mA, proxyA, mB, proxyB, 32) with 3x4 row matrices
built by the port's formula from a quaternion / origin / scale (the matrices are passed as given, so the formula is
checked by the "shape" cases); kind "shape" calls 0x1800a3060(shapeA, xfA, shapeB, xfB) with point-cloud shapes
(type 4) and CTransforms. Hits count the triangle / tetrahedron solves (0x1800f14b0 / 0x1800f1b80).
"""
import json, math, random, struct, sys
from nav_emu import NavEmu
from unicorn import UC_HOOK_CODE

SOLVE3, SOLVE4 = 0x1800f14b0, 0x1800f1b80


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def rows(q, o, s):  # nav-gjk.ts navTransformRows, float32 order
    x, y, z, w = q
    y2, z2, xx2 = f32(y + y), f32(z + z), f32(x * f32(x + x))
    xw2 = f32(f32(x + x) * w)
    m = [f32(f32(1 - f32(y * y2)) - f32(z * z2)), f32(f32(y2 * x) - f32(z2 * w)), f32(f32(y2 * w) + f32(z2 * x)), o[0],
         f32(f32(z2 * w) + f32(y2 * x)), f32(f32(1 - xx2) - f32(z * z2)), f32(f32(z2 * y) - xw2), o[1],
         f32(f32(z2 * x) - f32(y2 * w)), f32(xw2 + f32(z2 * y)), f32(f32(1 - xx2) - f32(y * y2)), o[2]]
    if s != 1.0:
        for k in (0, 1, 2, 4, 5, 6, 8, 9, 10):
            m[k] = f32(m[k] * s)
    return m


def cloud(rng, n, c, r, flat):
    pts = []
    for _ in range(n):
        p = [f32(c[k] + rng.uniform(-r, r)) for k in range(3)]
        if flat:
            p[2] = f32(c[2])
        pts.append(p)
    if n > 2 and rng.random() < 0.15:
        pts[-1] = list(pts[0])  # a repeated point
    return pts


def quat(rng):
    if rng.random() < 0.5:
        return [0.0, 0.0, 0.0, 1.0]
    v = [rng.gauss(0, 1) for _ in range(4)]
    l = math.sqrt(sum(a * a for a in v))
    return [f32(a / l) for a in v]


def make_case(rng):
    kind = "shape" if rng.random() < 0.4 else "gjk"
    flat = rng.random() < 0.4
    na, nb = rng.randint(1, 9), rng.randint(1, 9)
    ca = [rng.uniform(-50, 50) for _ in range(3)]
    sep = rng.choice([0.0, 0.5, 2.0, 4.0, 10.0, 40.0])
    d = [rng.gauss(0, 1) for _ in range(3)]
    l = math.sqrt(sum(a * a for a in d)) or 1
    rr = rng.choice([1.0, 8.0, 32.0])
    cb = [ca[k] + d[k] / l * (sep + rr) for k in range(3)]
    if flat:
        cb[2] = ca[2]
    A, B = cloud(rng, na, ca, rr, flat), cloud(rng, nb, cb, rr, flat)
    if rng.random() < 0.15 and na >= 2:  # B shares an edge of A
        B[0], B[1 % nb] = list(A[0]), list(A[1])
    xa = {"q": quat(rng), "o": [f32(rng.uniform(-5, 5)) for _ in range(3)] if rng.random() < 0.5 else [0.0, 0.0, 0.0],
          "s": rng.choice([1.0, 1.0, 1.0, 0.5, 2.0])}
    xb = {"q": quat(rng), "o": [0.0, 0.0, 0.0], "s": 1.0}
    if rng.random() < 0.5:
        xa = {"q": [0.0, 0.0, 0.0, 1.0], "o": [0.0, 0.0, 0.0], "s": 1.0}
        xb = dict(xa)
    return {"kind": kind, "A": A, "B": B, "xa": xa, "xb": xb}


def fl(v):
    return b"".join(struct.pack("<f", x) for x in v)


def run(e, c, hits):
    pa = e.put(fl([x for p in c["A"] for x in p]))
    pb = e.put(fl([x for p in c["B"] for x in p]))
    if c["kind"] == "gjk":
        def proxy(p, n):
            return e.put(struct.pack("<iiQf", n, 0, p, 1.0) + b"\0" * 0x64 + struct.pack("<f", 0.0) + b"\0" * 4)
        ma = e.put(fl(rows(c["xa"]["q"], c["xa"]["o"], c["xa"]["s"])))
        mb = e.put(fl(rows(c["xb"]["q"], c["xb"]["o"], c["xb"]["s"])))
        out = e.put(b"\0" * 0x20)
        e.call(0x1800f09d0, out, ma, proxy(pa, len(c["A"])), mb, proxy(pb, len(c["B"])), 0x20)
        v = struct.unpack("<7f", e.rd(out, 0x1c))
        return {"pA": v[0:3], "pB": v[3:6], "distance": v[6]}

    def shape(p, n):  # 0x1800a29c0's layout: aabb +0x00, points +0x18, count +0x20, type +0x28 = 4
        return e.put(b"\0" * 0x18 + struct.pack("<Qi", p, n) + b"\0" * 4 + b"\x04" + b"\0" * 7)

    def xf(t):
        return e.put(fl(t["o"] + [t["s"]] + t["q"]))
    _, x0 = e.call(0x1800a3060, shape(pa, len(c["A"])), xf(c["xa"]), shape(pb, len(c["B"])), xf(c["xb"]))
    return {"distance": struct.unpack("<f", struct.pack("<I", x0 & 0xffffffff))[0]}


if __name__ == "__main__":
    out_path, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rng = random.Random(seed)
    cases = []
    for k in range(n):
        e = NavEmu()
        hits = {"tri": 0, "tet": 0}
        e.u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: hits.__setitem__("tri", hits["tri"] + 1), begin=SOLVE3, end=SOLVE3)
        e.u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: hits.__setitem__("tet", hits["tet"] + 1), begin=SOLVE4, end=SOLVE4)
        c = make_case(rng)
        c["out"] = run(e, c, hits)
        c["hits"] = hits
        cases.append(c)
    json.dump(cases, open(out_path, "w"))
    print("cases", n, "tri", sum(1 for c in cases if c["hits"]["tri"]), "tet", sum(1 for c in cases if c["hits"]["tet"]),
          "zero", sum(1 for c in cases if c["out"]["distance"] == 0))

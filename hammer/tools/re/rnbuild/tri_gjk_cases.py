"""vphysics2.dll 20261124's second GJK copy 0x18037a1c0 (RnMeshCreate's closed test) run in unicorn; dumps
web/src/lib/rnbuild/tri-gjk.vectors.json for tri-gjk.test.ts.

Units on random simplices (0xd4-byte simplex: count, 4 x 0x2c vertices, weights +0xb4): the triangle solve 0x18037b750,
the tetrahedron solve 0x18037be20, the search direction 0x18037acc0, the metric 0x18037b210, the barycentrics
0x180379ef0. Whole runs: 0x18037a1c0 on random point sets with identity rows, from an empty cache and again from the
cache it left (the start's metric test); the triangle-pair distance 0x180129800 on shapes built by 0x180128e70 +
0x180129c50 with the identity transform DAT_180469c20, as 0x180165350 builds them.

    python tri_gjk_cases.py <out.json>
"""
import json, math, random, struct, sys
from unicorn.x86_const import UC_X86_REG_XMM0
from rb_emu import RbEmu, f32

SOLVE3, SOLVE4, DIR, METRIC, BARY = 0x18037b750, 0x18037be20, 0x18037acc0, 0x18037b210, 0x180379ef0
GJK, PAIR, SHAPE_CTOR, SHAPE_SET = 0x18037a1c0, 0x180129800, 0x180128e70, 0x180129c50
IDENTITY_XF, ZERO = 0x180469c20, 0x1803f4280


def xmm0f(e):
    return struct.unpack("<f", struct.pack("<I", e.u.reg_read(UC_X86_REG_XMM0) & 0xffffffff))[0]


def put_simplex(e, verts):
    b = bytearray(0xd4)
    struct.pack_into("<i", b, 0, len(verts))
    for i, (ia, ib, wa, wb, w) in enumerate(verts):
        struct.pack_into("<ii9f", b, 4 + 0x2c * i, ia, ib, *wa, *wb, *w)
    return e.put(bytes(b))


def read_simplex(e, p):
    n = e.i32(p)
    vs = []
    for i in range(max(0, min(n, 4))):
        o = p + 4 + 0x2c * i
        vs.append({"iA": e.i32(o), "iB": e.i32(o + 4), "wA": e.fs(o + 8, 3), "wB": e.fs(o + 0x14, 3),
                   "w": e.fs(o + 0x20, 3)})
    return {"count": n, "v": vs, "lam": e.fs(p + 0xb4, 4)}


def rvec(R, s):
    k = R.random()
    if k < 0.15:  # integer lattice: ties, zeros, exact cancellations
        return [f32(R.randint(-3, 3) * s / 4) for _ in range(3)]
    return [f32(R.uniform(-s, s)) for _ in range(3)]


def rsimplex(R, n):
    s = 10 ** R.uniform(-3, 3)
    off = rvec(R, s * R.choice([0, 0.5, 2]))
    vs = []
    for i in range(n):
        w = [f32(a + b) for a, b in zip(rvec(R, s), off)]
        if R.random() < 0.08 and vs:  # repeated vertex
            w = list(vs[-1][4])
        vs.append((R.randrange(8), R.randrange(8), rvec(R, s), rvec(R, s), w))
    return vs


def flat(R, n):
    """A simplex in the plane z = 0 around the origin (the solves' degenerate interior: a zero volume / area fails)."""
    vs = []
    for i in range(n):
        a = 2 * math.pi * (i + R.uniform(-0.2, 0.2)) / n
        r = R.uniform(0.5, 3)
        w = [f32(r * math.cos(a)), f32(r * math.sin(a)), 0.0] if n == 4 else [f32(r * math.cos(a)), 0.0, 0.0]
        vs.append((i, i, rvec(R, 1), rvec(R, 1), w))
    return vs


def units(e, R):
    out = {"solve3": [], "solve4": [], "dir": [], "metric": [], "bary": []}
    for k in range(300):
        for name, fn, n in (("solve3", SOLVE3, 3), ("solve4", SOLVE4, 4)):
            e.reset()
            vs = rsimplex(R, n) if k >= 30 else flat(R, n)
            p = put_simplex(e, vs)
            ok = e.call(fn, p) & 0xff
            out[name].append({"in": vs, "ok": ok, "out": read_simplex(e, p)})
        e.reset()
        n = R.randint(1, 4)
        vs = rsimplex(R, n)
        p = put_simplex(e, vs)
        d = e.malloc(16)
        e.call(DIR, p, d)
        out["dir"].append({"in": vs, "out": e.fs(d, 3)})
        e.call(METRIC, p)
        out["metric"].append({"in": vs, "out": xmm0f(e)})
        tri = [rvec(R, 10 ** R.uniform(-2, 2)) for _ in range(3)]
        pa, pb, pc, po = e.putf(tri[0]), e.putf(tri[1]), e.putf(tri[2]), e.malloc(16)
        e.call(BARY, po, pa, pb, pc, ZERO)
        out["bary"].append({"in": tri, "out": e.fs(po, 4)})
    return out


def cloud(R):
    k = R.random()
    s = 10 ** R.uniform(-1, 3)
    n = R.choice([1, 2, 3, 3, 3, 4, 5, 6, 8, 11])
    c = rvec(R, s * 3)
    if k < 0.1:  # collinear
        d = rvec(R, 1)
        return [f32(c[j] + d[j] * R.uniform(-s, s)) for _ in range(n) for j in range(3)], n
    if k < 0.2:  # coplanar (z fixed)
        return [f32(c[0] + R.uniform(-s, s)) if j == 0 else f32(c[1] + R.uniform(-s, s)) if j == 1 else c[2]
                for _ in range(n) for j in range(3)], n
    pts = []
    for _ in range(n):
        pts += [f32(c[j] + R.uniform(-s, s)) for j in range(3)]
    if k < 0.3 and n > 1:  # duplicated point
        pts[3:6] = pts[0:3]
    return pts, n


def proxy(e, pts, n):
    pp = e.putf(pts) if pts else e.malloc(16)
    p = e.malloc(0x80)
    e.u.mem_write(p, struct.pack("<iiQf", n, 0, pp, 1.0) + bytes(0x80 - 0x14))
    return p


ROWS = struct.pack("<12f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)


def gjk_run(e, a, na, b, nb, cache_in):
    pa, pb = proxy(e, a, na), proxy(e, b, nb)
    ra, rb = e.put(ROWS), e.put(ROWS)
    c = e.put(cache_in)
    o = e.malloc(0x20)
    e.u.mem_write(o, bytes(0x20))
    e.call(GJK, o, ra, pa, rb, pb, c, 0x20)
    raw = e.read(c, 0x2c)
    cache = {"metric": struct.unpack_from("<f", raw, 0)[0], "count": struct.unpack_from("<i", raw, 4)[0],
             "iA": list(raw[8:12]), "iB": list(raw[12:16]), "lam": list(struct.unpack_from("<4f", raw, 16))}
    return {"pA": e.fs(o, 3), "pB": e.fs(o + 0xc, 3), "distance": e.f(o + 0x18), "cache": cache}, raw


def wholes(e, R):
    out = []
    for k in range(300):
        a, na = cloud(R)
        b, nb = cloud(R)
        if R.random() < 0.3:  # overlapping: b near a's points
            b = [f32(x + R.uniform(-1, 1)) for x in a[:nb * 3]] + b[len(a[:nb * 3]):]
        e.reset()
        r1, raw = gjk_run(e, a, na, b, nb, bytes(0x2c))
        # warm start: the same proxies, slightly moved, from the cache the first run left
        b2 = [f32(x * (1 + R.uniform(-1e-3, 1e-3))) for x in b]
        e.reset()
        r2, _ = gjk_run(e, a, na, b2, nb, raw)
        out.append({"a": a, "b": b, "b2": b2, "cold": r1, "warm": r2, "cacheIn": list(raw)})
    return out


def shape(e, tri):
    s = e.malloc(0x200)
    e.u.mem_write(s, bytes(0x200))
    e.call(SHAPE_CTOR, s)
    e.u.mem_write(s + 0x30, struct.pack("<ii", 0, 8))
    e.call(SHAPE_SET, s, e.putf(tri), 3, IDENTITY_XF)
    return s


def tri(R):
    s = 10 ** R.uniform(-1, 3)
    c = rvec(R, s * 2)
    return [f32(c[j] + R.uniform(-s, s)) for _ in range(3) for j in range(3)]


def pairs(e, R):
    out = []
    for k in range(300):
        ta = tri(R)
        m = R.random()
        if m < 0.2:  # shares a vertex position (the caller skips shared indices, not positions)
            tb = ta[0:3] + tri(R)[3:]
        elif m < 0.35:  # touching edge to face, within float noise
            tb = [f32(x + R.uniform(-1e-6, 1e-6)) for x in ta[3:6] + ta[0:3]] + tri(R)[6:]
        elif m < 0.5:  # coplanar, overlapping
            tb = [f32(x + R.uniform(-2, 2)) if (i % 3) != 2 else ta[i] for i, x in enumerate(ta)]
        elif m < 0.6:  # degenerate (collinear) triangle
            tb = ta[0:3] + [f32((ta[j] + ta[3 + j]) * 0.5) for j in range(3)] + ta[3:6]
        else:
            tb = tri(R)
        e.reset()
        sa, sb = shape(e, ta), shape(e, tb)
        e.call(PAIR, sa, IDENTITY_XF, sb, IDENTITY_XF)
        out.append({"a": ta, "b": tb, "distance": xmm0f(e)})
    return out


def run():
    e = RbEmu()
    R = random.Random(51)
    res = {"units": units(e, R), "gjk": wholes(e, R), "pairs": pairs(e, R)}
    for k, v in res["units"].items():
        print(k, len(v), file=sys.stderr)
    print("gjk", len(res["gjk"]), "pairs", len(res["pairs"]),
          "touching", sum(1 for p in res["pairs"] if p["distance"] < 1.1920929e-7), file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

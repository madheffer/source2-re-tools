"""IVPhysics2 vf 0x190 (vphysics2.dll 20261124 0x180073970) run in unicorn: the expected outputs of
web/src/lib/navgen/rn-query/hull-distance.ts (navGenHullDistance) and of the GJK distance 0x1802ec220 behind it.

    python hull_distance_emu.py web/src/lib/navgen/rn-query/hull-distance.vectors.json

Cases are seeded here (point sets with 1..40 points and one of 300, matrix3x4 transforms, separated, touching,
overlapping, flat and repeated sets). For each case the file holds the vf 0x190 result ("d") and 0x1802ec220's own
output for the same proxies ("gjk": distance, witness points, cache metric / count after the run).
0x180073970(this, xfA, ptsA, countA, xfB, ptsB, countB) -> xmm0; 0x1802ec220(out, xfA cols, proxyA, xfB cols, proxyB,
cache, iterations) with the proxy 0x18029b6f0 builds (count +0, points +8, scale 1.0 +0x10, box byte 0 +0x14) and the
cache 0x1802eca10 builds (+0x04 count 0, +0x20..+0x2b zero).
"""
import json, math, random, struct, sys
from rn_emu import Emu, f32

R = random.Random(20261216)
VF190, GJK = 0x180073970, 0x1802ec220


def rot_rows():
    q = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    w, x, y, z = (c / n for c in q)
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]


def m34(identity, t):
    r = [[1, 0, 0], [0, 1, 0], [0, 0, 1]] if identity else rot_rows()
    return [f32(v) for v in (r[0] + [t[0]] + r[1] + [t[1]] + r[2] + [t[2]])]


def pts(n, s=1.0, flat=False):
    return [f32(0 if flat and k % 3 == 2 else R.uniform(-s, s)) for _ in range(n) for k in range(3)]


def cases():
    out = []
    for i in range(160):
        na, nb = R.choice([1, 2, 3, 4, 5, 8, 12, 20, 40]), R.choice([1, 2, 3, 4, 6, 8, 16, 33])
        gap = R.choice([0, 0.1, 0.12, 0.125, 0.13, 0.5, 1, 3, 10]) if i % 4 else R.uniform(-2, 6)
        ta = [f32(R.uniform(-5, 5)) for _ in range(3)]
        dirn = [R.gauss(0, 1) for _ in range(3)]
        dl = math.sqrt(sum(x * x for x in dirn))
        tb = [f32(ta[k] + dirn[k] / dl * (2 + gap)) for k in range(3)]
        out.append({"xfA": m34(i % 5 == 0, ta), "ptsA": pts(na, 1, i % 7 == 3),
                    "xfB": m34(i % 6 == 0, tb), "ptsB": pts(nb, 1, i % 9 == 4)})
    # repeated points, a big set (indices past 255 are kept as bytes by the cache), far sets
    p = pts(1) * 5
    out.append({"xfA": m34(True, [0, 0, 0]), "ptsA": p, "xfB": m34(True, [3, 0, 0]), "ptsB": pts(4)})
    out.append({"xfA": m34(False, [0, 0, 0]), "ptsA": pts(300, 2), "xfB": m34(False, [5, 1, 0]), "ptsB": pts(300, 2)})
    out.append({"xfA": m34(True, [0, 0, 0]), "ptsA": pts(8), "xfB": m34(True, [900, 400, -20]), "ptsB": pts(8)})
    return out


def run_vf190(e, c):
    e.reset()
    a, b = e.putf(*c["xfA"]), e.putf(*c["xfB"])
    pa, pb = e.putf(*c["ptsA"]), e.putf(*c["ptsB"])
    e.call(VF190, (0, a, pa, len(c["ptsA"]) // 3), stack=[b, pb, len(c["ptsB"]) // 3])
    return e.xmm0f()


def cols(m):
    return [m[0], m[4], m[8], m[1], m[5], m[9], m[2], m[6], m[10], m[3], m[7], m[11]]


def run_gjk(e, c):
    e.reset()
    a, b = e.putf(*cols(c["xfA"])), e.putf(*cols(c["xfB"]))
    def proxy(p):
        return e.put(struct.pack("<i4xQf4x", len(p) // 3, e.putf(*p), 1.0) + b"\0" * 0x20)
    pa, pb = proxy(c["ptsA"]), proxy(c["ptsB"])
    cache = e.put(b"\0" * 0x30)
    out = e.put(b"\0" * 0x20)
    e.call(GJK, (out, a, pa, b), stack=[pb, cache, 0x20])
    o = e.readf(out, 7)
    metric, count = struct.unpack("<fi", e.read(cache, 8))
    return {"distance": o[0], "pA": o[1:4], "pB": o[4:7], "metric": metric, "count": count}


if __name__ == "__main__":
    e = Emu()
    res = []
    for c in cases():
        res.append({"case": c, "d": run_vf190(e, c), "gjk": run_gjk(e, c)})
    json.dump(res, open(sys.argv[1], "w"), separators=(",", ":"))
    zero = sum(1 for r in res if r["d"] == 0)
    print(len(res), "cases,", zero, "returned 0; counts", sorted(set(r["gjk"]["count"] for r in res)))

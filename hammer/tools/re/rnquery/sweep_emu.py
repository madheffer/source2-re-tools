"""The shape sweep behind IVPhysics2World vf 0x580 (vphysics2.dll 20261124 0x180202b00) run in unicorn, part by part:
the expected outputs of web/src/lib/navgen/rn-query/sweep-*.ts and toi*.ts.

    python sweep_emu.py <part> <out.json[.gz]>     part: motion | toi | world

motion: 0x1801e85a0 (sweep from two matrices), 0x1801b5840 (transform at t), 0x180128ff0 (point bounds).
dpps is hooked to the hardware's sum (rn_emu.Emu(dpps=True)).
"""
import json, math, random, struct, sys
from rn_emu import Emu, f32, amd_rsqrt

R = random.Random(202612165)


def v3(a, b):
    return [f32(R.uniform(a, b)) for _ in range(3)]


def quat():
    q = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    return [f32(c / n) for c in q]


def quat_cols(q):
    """Column-major rotation of q (x, y, z, w), rounded to float32 (any valid-ish rotation will do as input)."""
    x, y, z, w = q
    return [f32(v) for v in (1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y),
                             2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x),
                             2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y))]


def matrix():
    k = R.random()
    if k < 0.2:
        rot = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
    elif k < 0.3:  # half turns (trace < 0 cases)
        rot = quat_cols(R.choice([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]))
    else:
        rot = quat_cols(quat())
    return rot + v3(-20, 20)


def motion_cases():
    out = []
    for i in range(120):
        a = matrix()
        b = a[:] if i % 6 == 0 else matrix()
        if i % 6 == 1:
            b = a[:9] + v3(-20, 20)
        c = {"lc": v3(-2, 2) if i % 3 else [0.0, 0.0, 0.0], "a": a, "b": b,
             "t": [f32(R.choice([0.0, 1.0, R.random(), R.random()])) for _ in range(3)],
             "pos": v3(-10, 10), "q": quat(), "pts": [f32(R.uniform(-3, 3)) for _ in range(3 * R.randint(1, 9))]}
        out.append(c)
    return out


def run_motion(e, c):
    e.reset()
    out = e.put(b"\0" * 0x50)
    e.call(0x1801e85a0, (out, e.putf(*c["lc"]), e.putf(*c["a"]), e.putf(*c["b"])))
    sw = e.readf(out, 20)
    at = []
    for t in c["t"]:
        xf = e.put(b"\0" * 0x30)
        e.call(0x1801b5840, (out, xf), xmm={2: t})
        at.append(e.readf(xf, 12))
    bb = e.put(b"\0" * 0x18)
    n = len(c["pts"]) // 3
    e.call(0x180128ff0, (bb, e.putf(*c["pos"], 1.0, *c["q"]), e.putf(*c["pts"]), n))
    return {"sweep": sw, "at": at, "bounds": e.readf(bb, 6)}


def cloud(kind):
    """A proxy's points: a box's corners, a random cloud, a segment, a point, a cylinder ring."""
    if kind == "box":
        h = v3(0.2, 2)
        return [f32(s * h[k]) for s in [-1, 1] for t in [-1, 1] for u in [-1, 1] for k, s in ((0, s), (1, t), (2, u))]
    if kind == "cloud":
        return [f32(R.uniform(-1.5, 1.5)) for _ in range(3 * R.randint(4, 14))]
    if kind == "segment":
        return v3(-1, 1) + v3(-1, 1)
    if kind == "point":
        return v3(-0.5, 0.5)
    pts = []
    r, h = f32(R.uniform(0.3, 1.5)), f32(R.uniform(0.5, 3))
    for k in range(16):
        a = 2 * math.pi * k / 16
        pts += [f32(r * math.cos(a)), f32(r * math.sin(a)), 0.0, f32(r * math.cos(a)), f32(r * math.sin(a)), h]
    return pts


def proxy(kind):
    p = {"pts": cloud(kind), "scale": f32(R.choice([1.0, 1.0, 0.5, 2.0])), "box": None,
         "radius": f32(R.choice([0.0625, 0.0625, 0.0, 0.5, 1.0]))}
    if kind == "box" and R.random() < 0.5:
        lo, hi = v3(-1.5, -0.2), v3(0.2, 1.5)
        p["box"] = [lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]]
        p["pts"] = []
    return p


def sweep_pair():
    """A start and an end matrix; still, translating or turning."""
    a = matrix()
    k = R.random()
    if k < 0.2:
        b = a[:]
    elif k < 0.6:
        b = a[:9] + [f32(x + R.uniform(-12, 12)) for x in a[9:]]
    else:
        b = matrix()
        b[9:] = [f32(x + R.uniform(-12, 12)) for x in a[9:]]
    return {"lc": v3(-1, 1) if R.random() < 0.5 else [0.0, 0.0, 0.0], "a": a, "b": b}


def toi_cases():
    out = []
    kinds = ("box", "cloud", "segment", "point", "cylinder")
    for i in range(2000):
        sa, sb = sweep_pair(), sweep_pair()
        # aim B's path through A's: B starts near A's start offset, ends across it
        sb["a"][9:] = [f32(x + R.uniform(-6, 6)) for x in sa["a"][9:]]
        sb["b"][9:] = [f32(x + R.uniform(-6, 6)) for x in sa["b"][9:]]
        out.append({"A": proxy(R.choice(kinds)), "B": proxy(R.choice(kinds)), "sa": sa, "sb": sb,
                    "tMax": f32(R.choice([1.0, 1.0, 0.5, R.random()])), "iter": R.choice([0x20, 0x20, 0x20, 3, 1])})
    return out


def put_proxy(e, p):
    n = len(p["pts"]) // 3
    pts = e.putf(*p["pts"]) if n else 0
    box = p["box"] or [0.0] * 6
    blob = struct.pack("<i4xQfB3x6fQff", 8 if p["box"] else n, pts, p["scale"], 1 if p["box"] else 0, *box, 0,
                       p["radius"], 0.0)
    return e.put(blob)


def put_sweep(e, s):
    out = e.put(b"\0" * 0x50)
    e.call(0x1801e85a0, (out, e.putf(*s["lc"]), e.putf(*s["a"]), e.putf(*s["b"])))
    return out


def run_toi(e, c):
    e.reset()
    pa, pb = put_proxy(e, c["A"]), put_proxy(e, c["B"])
    sa, sb = put_sweep(e, c["sa"]), put_sweep(e, c["sb"])
    r = e.call(0x1802dddd0, (sa, pa, sb, pb), stack=[("f", c["tMax"]), c["iter"]])
    return {"state": r & 0xffffffff, "t": struct.unpack("<f", struct.pack("<I", r >> 32))[0]}


if __name__ == "__main__":
    part, path = sys.argv[1], sys.argv[2]
    e = Emu(rsqrt=amd_rsqrt(), dpps=True)
    if part == "motion":
        cs = motion_cases()
        out = [{"case": c, "expect": run_motion(e, c)} for c in cs]
    elif part == "toi":
        cs = toi_cases()
        out = [{"case": c, "expect": run_toi(e, c)} for c in cs]
        from collections import Counter
        print(Counter(o["expect"]["state"] for o in out))
    else:
        raise SystemExit("unknown part " + part)
    data = json.dumps(out, separators=(",", ":")).encode()
    if path.endswith(".gz"):
        import gzip
        data = gzip.compress(data, mtime=0)
    open(path, "wb").write(data)
    print(len(out), "cases")

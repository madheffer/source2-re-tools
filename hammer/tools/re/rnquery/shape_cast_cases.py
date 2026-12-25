"""Cases for shape_cast_emu.py (seeded): sphere, capsule, hull and mesh box casts, identity and rotated transforms,
casts longer than 512, starts inside, max fractions below 1.

    python shape_cast_cases.py <out.json>
"""
import json, math, random, struct, sys

f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
R = random.Random(20261216)


def v3(a, b):
    return [f32(R.uniform(a, b)) for _ in range(3)]


def xform(identity):
    if identity:
        return [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
    q = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    w, x, y, z = (c / n for c in q)
    # columns: x axis, y axis, z axis, origin
    m = [1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y),
         2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x),
         2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]
    return [f32(c) for c in m] + v3(-4, 4)


def cast(long=False):
    start = v3(-12, 12)
    target = v3(-2, 2)
    d = [t - s for t, s in zip(target, start)]
    k = R.choice([1.0, 1.5, 2.0, 0.6]) if not long else 600 / max(1e-3, math.sqrt(sum(x * x for x in d)))
    if long:
        start = [f32(t - x * k * 0.5) for t, x in zip(target, d)]
    return start, [f32(x * k) for x in d]


def base(kind, identity, long=False):
    s, d = cast(long)
    return {"kind": kind, "xf": xform(identity), "start": s, "delta": d, "ext": v3(0.1, 2.5),
            "maxf": 1.0 if R.random() < 0.7 else f32(R.uniform(0.2, 1))}


def cube(s=1.0):
    return [f32(x * s) for x in (-1, -1, -1, 1, -1, -1, 1, 1, -1, -1, 1, -1, -1, -1, 1, 1, -1, 1, 1, 1, 1, -1, 1, 1)]


CUBE_T = [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7]
FLOOR_V = [-10, -10, 0, 10, -10, 0, 10, 10, 0, -10, 10, 0]
FLOOR_T = [0, 1, 2, 0, 2, 3]


def adjacency(t):
    adj = []
    for i in range(0, len(t), 3):
        for k in range(3):
            a, b = t[i + k], t[i + (k + 1) % 3]
            o = -1
            for j in range(0, len(t), 3):
                if j == i:
                    continue
                for m in range(3):
                    if t[j + m] == b and t[j + (m + 1) % 3] == a:
                        o = t[j + (m + 2) % 3]
            adj.append(o)
    return adj


def mesh(v, t, split, flags, adj):
    def box(ids):
        mn = [min(v[i * 3 + k] for i in ids) for k in range(3)]
        mx = [max(v[i * 3 + k] for i in ids) for k in range(3)]
        return mn, mx
    nt = len(t) // 3
    allv = list(range(len(v) // 3))
    mn, mx = box(allv)
    if not split:
        nodes = [[*mn, (3 << 30) | nt, *mx, 0]]
    else:
        h = nt // 2
        a, b = box(t[:h * 3]), box(t[h * 3:])
        nodes = [[*mn, (0 << 30) | 2, *mx, 0], [*a[0], (3 << 30) | h, *a[1], 0],
                 [*b[0], (3 << 30) | (nt - h), *b[1], h]]
    return {"min": mn, "max": mx, "nodes": nodes, "vertices": v, "triangles": t,
            "adjacency": adjacency(t) if adj else [], "materials": [i % 3 for i in range(nt)], "flags": flags}


def cases():
    out = []
    for i in range(24):
        c = base("sphere", i % 3 == 0, long=i % 8 == 7)
        c.update(c=v3(-2, 2), r=f32(R.uniform(0.3, 3)))
        out.append(c)
    for i in range(30):
        c = base("capsule", i % 3 == 0, long=i % 8 == 7)
        h = f32(R.uniform(0, 6))
        c.update(p0=[0, 0, -h], p1=[0, 0, h], r=f32(R.uniform(0.3, 2))) if i % 2 else \
            c.update(p0=v3(-3, 3), p1=v3(-3, 3), r=f32(R.uniform(0.3, 2)))
        if i < 6:  # centred on the cast line (the 0.2846 case's family)
            c.update(xf=xform(True), start=[-10, 0, 0], delta=[20, 0, 0], ext=[1, 1, 1], maxf=1.0,
                     p0=[0, 0, -h - 1], p1=[0, 0, h + 1])
        out.append(c)
    for i in range(30):
        c = base("hull", i % 3 == 0, long=i % 8 == 7)
        pts = cube() if i % 2 else [f32(R.uniform(-2, 2)) for _ in range(3 * R.randint(4, 16))]
        c.update(pts=pts, point=v3(-0.5, 0.5), scale=f32(R.choice([1, 2, 0.5, R.uniform(0.3, 3)])))
        out.append(c)
    for i in range(36):
        closed = i % 2 == 0
        identity = i % 3 == 0
        v = cube(f32(R.uniform(1, 4))) if closed else FLOOR_V
        t = CUBE_T if closed else FLOOR_T
        c = base("mesh", identity, long=i % 9 == 8)
        if not closed:
            c["start"][2] = f32(abs(c["start"][2]) + 1)
        scaled = (not identity) and i % 4 == 1
        c.update(mesh=mesh(v, t, i % 4 >= 2, 1 if closed else 0, i % 6 < 3),
                 scale=[1, 1, 1] if not scaled else v3(0.5, 2), scaled=scaled, nmat=R.choice([0, 2, 3]))
        out.append(c)
    # starts inside
    c = base("sphere", True); c.update(start=[0.2, 0, 0], c=[0, 0, 0], r=2.0); out.append(c)
    c = base("hull", True); c.update(start=[0.1, 0.2, 0], pts=cube(), point=[0, 0, 0], scale=2.0); out.append(c)
    c = base("mesh", True)
    c.update(start=[0.1, 0.2, 0.3], mesh=mesh(cube(3), CUBE_T, False, 1, True), scale=[1, 1, 1], scaled=False, nmat=0)
    out.append(c)
    out += ray_cases()
    return out


def planes_of(kind):
    if kind == 0:  # the unit cube's faces
        return [f32(x) for x in (1, 0, 0, 1, -1, 0, 0, 1, 0, 1, 0, 1, 0, -1, 0, 1, 0, 0, 1, 1, 0, 0, -1, 1)]
    pl = []
    for _ in range(R.randint(4, 10)):
        n = [R.gauss(0, 1) for _ in range(3)]
        l = math.sqrt(sum(x * x for x in n))
        pl += [f32(x / l) for x in n] + [f32(R.uniform(0.5, 2))]
    return pl


def ray_cases():
    """vf 0x10 (local start and direction, max fraction)."""
    out = []
    for i in range(96):
        kind = ("sphere", "capsule", "hull", "mesh")[i % 4]
        s, d = cast(long=False)
        c = {"kind": kind, "mode": "ray", "start": s, "delta": d,
             "maxf": 1.0 if R.random() < 0.7 else f32(R.uniform(0.2, 1))}
        if i % 12 == 5:  # inside / on the shape
            c["start"] = v3(-0.3, 0.3)
        if i % 24 == 9:
            c["delta"] = [0.0, 0.0, 0.0]
        if kind == "sphere":
            c.update(c=v3(-2, 2), r=f32(R.uniform(0.3, 3)))
        elif kind == "capsule":
            c.update(p0=v3(-3, 3), p1=v3(-3, 3) if i % 3 else [0.0, 0.0, 0.0], r=f32(R.uniform(0.3, 2)))
        elif kind == "hull":
            c.update(pts=cube(), point=[0, 0, 0], planes=planes_of(i % 3), scale=f32(R.choice([1, 2, 0.5])))
        else:
            closed = i % 8 == 3
            v = cube(f32(R.uniform(1, 4))) if closed else FLOOR_V
            t = CUBE_T if closed else FLOOR_T
            if not closed:
                c["start"][2] = f32(abs(c["start"][2]) + 1)
            c.update(mesh=mesh(v, t, i % 16 >= 8, 1 if closed else 0, True), scale=v3(0.5, 2) if i % 5 == 1 else
                     [1, 1, 1], scaled=False, nmat=R.choice([0, 2, 3]))
        out.append(c)
    return out


if __name__ == "__main__":
    json.dump(cases(), open(sys.argv[1], "w"))

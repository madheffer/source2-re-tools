# GenerateConnections cases for stageb_emu.py (fn "connections", 0x18006ea50): floors of quads / triangles /
# pentagons with gaps, steps and tilts between the cells, rotated and offset, some vertices with non-default gravity
# records, over the bound arguments' range.
#   python conn_cases.py <out.json> [count] [seed] [then: bottleneck | multi | boundary | small]
import json, math, random, struct, sys

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]


def normal(pos, vs):
    a, b, c = (pos[3 * v:3 * v + 3] for v in vs[:3])
    e1 = [b[k] - a[k] for k in range(3)]
    e2 = [c[k] - a[k] for k in range(3)]
    n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
    l = math.sqrt(sum(x * x for x in n)) or 1.0
    return [x / l for x in n]


def scene(rng):
    pos, polys, recs = [], [], []
    nx, ny = rng.randint(1, 4), rng.randint(1, 3)
    size = rng.choice([8.0, 16.0, 32.0, 5.5])
    ang = rng.uniform(0, 2 * math.pi)
    ca, sa = math.cos(ang), math.sin(ang)
    ox, oy, oz = rng.uniform(-300, 300), rng.uniform(-300, 300), rng.uniform(-50, 50)
    odd_recs = rng.random() < 0.3

    def vert(x, y, z):
        X, Y = ca * x - sa * y + ox, sa * x + ca * y + oy
        pos.extend([X, Y, z + oz])
        if odd_recs and rng.random() < 0.3:
            recs.append({"dir": [0.0, f32(-0.6), f32(-0.8)], "isDefault": False})
        else:
            recs.append({"dir": None, "isDefault": True})
        return len(pos) // 3 - 1

    for j in range(ny):
        w = size * rng.choice([1.0, 1.0, 0.5, 1.5])
        shift = rng.choice([0.0, 0.0, size * 0.3])
        for i in range(nx):
            gx = rng.choice([0.0, 0.0, 0.25, 0.75, 1.25, 3.0])
            gy = rng.choice([0.0, 0.0, 0.5, 1.0])
            z = rng.choice([0.0, 0.0, 2.0, 8.0, 17.0]) + rng.choice([0.0, 0.0, rng.uniform(-1, 1)])
            tilt = rng.choice([0.0, 0.0, 0.3])
            x0, y0 = shift + i * (w + gx), j * (size + gy)
            c = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + size), (x0, y0 + size)]
            zc = [z + tilt * (p[0] - x0) for p in c]
            kind = rng.random()
            if kind < 0.5:
                vs = [vert(c[k][0], c[k][1], zc[k]) for k in range(4)]
                polys.append(vs)
            elif kind < 0.8:
                vs = [vert(c[k][0], c[k][1], zc[k]) for k in range(4)]
                polys.append([vs[0], vs[1], vs[2]])
                polys.append([vs[0], vs[2], vs[3]])
            else:
                vs = [vert(c[0][0], c[0][1], zc[0]), vert(c[1][0] - w / 3, c[1][1], zc[1]),
                      vert(c[1][0], c[1][1] + size / 3, zc[1]), vert(c[2][0], c[2][1], zc[2]),
                      vert(c[3][0], c[3][1], zc[3])]
                polys.append(vs)
    if rng.random() < 0.4:
        # a bent edge (two edges with a slight dip) over a straight one: two connections to one poly
        s, b, g = size, rng.choice([0.05, 0.2, 0.5]), rng.choice([0.0, 0.3, 0.8])
        x0, y0, z = -2 * s, -2 * s, rng.choice([0.0, 1.0])
        bent = [vert(x0, y0, z), vert(x0 + s / 2, y0 - b, z), vert(x0 + s, y0, z), vert(x0 + s, y0 + s, z),
                vert(x0, y0 + s, z)]
        flat = [vert(x0, y0 - s - g, z), vert(x0 + s, y0 - s - g, z), vert(x0 + s, y0 - g - b, z),
                vert(x0, y0 - g - b, z)]
        polys += [bent, flat]
    out = []
    for vs in polys:
        out.append({"count": len(vs), "verts": vs, "normal": normal(pos, vs), "i44": 0, "i64": -1, "b62": 0,
                    "b40": 0, "conn": None})
    rng.shuffle(out)
    return pos, out, recs


def main():
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 5)
    cases = []
    for k in range(n):
        pos, polys, recs = scene(rng)
        args = [f32(rng.choice([1.0, 2.0, 4.0])), f32(rng.choice([1.5, 3.0, 0.5])), f32(rng.choice([0.5, 1.0])),
                f32(rng.choice([0.75, 10.0, 45.0])), rng.choice([0, 1]), f32(rng.choice([0.5, 0.0, 2.0])),
                rng.choice([0, 1])]
        then = sys.argv[4] if len(sys.argv) > 4 else None
        if then == "bottleneck":
            args.append(f32(rng.choice([4.0, 8.0, 12.0, 20.0])))
        elif then == "multi":
            args.append(f32(rng.choice([0.01, 0.5, 2.0])))
        elif then == "small":
            args += [f32(rng.choice([-1.0, 10.0, 64.0, 300.0, 2000.0])), rng.choice([0, 0, 0, 1])]
        cases.append({"fn": "connections", "then": then, "pos": pos, "recs": recs, "polys": polys, "args": args})
    json.dump(cases, open(sys.argv[1], "w"))


main()

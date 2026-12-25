"""Cases for gravity_mesh_emu.py: python gravity_mesh_cases.py <cases.json>"""
import json, math, random, struct, sys

F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
rnd = random.Random(7)


def unit(x, y, z):
    l = math.sqrt(x * x + y * y + z * z) or 1
    return [F(x / l), F(y / l), F(z / l)]


def grid(n, size, h, ox=0.0, oy=0.0):
    v, t, nrm = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = ox + i * size / n, oy + j * size / n
            z = h * math.sin(x * 0.01) * math.cos(y * 0.013)
            v += [F(x), F(y), F(z)]
            nrm += unit(-h * 0.01 * math.cos(x * 0.01), h * 0.013 * math.sin(y * 0.013), 1)
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            t += [a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]
    return v, t, nrm


def sphere(r, rings, cols, c=(0, 0, 0)):
    v, t, nrm = [], [], []
    for j in range(rings + 1):
        th = math.pi * j / rings
        for i in range(cols):
            ph = 2 * math.pi * i / cols
            d = (math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))
            v += [F(c[k] + r * d[k]) for k in range(3)]
            nrm += unit(*d)
    for j in range(rings):
        for i in range(cols):
            a, b = j * cols + i, j * cols + (i + 1) % cols
            t += [a, b, b + cols, a, b + cols, a + cols]
    return v, t, nrm


def soup(n, span):
    v, t, nrm = [], [], []
    for k in range(n):
        c = [rnd.uniform(-span, span) for _ in range(3)]
        for _ in range(3):
            v += [F(c[i] + rnd.uniform(-40, 40)) for i in range(3)]
            nrm += unit(rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))
        t += [3 * k, 3 * k + 1, 3 * k + 2]
    return v, t, nrm


def queries(v, n, pad):
    xs, ys, zs = v[0::3], v[1::3], v[2::3]
    lo, hi = [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]
    q = [[F(rnd.uniform(lo[i] - pad, hi[i] + pad)) for i in range(3)] for _ in range(n)]
    q += [[v[3 * k], v[3 * k + 1], F(v[3 * k + 2] + 7)] for k in range(0, len(v) // 3, max(1, len(v) // 30))]
    q += [[F(hi[0] + 2000), F(hi[1]), F(hi[2])]]  # nothing within 500
    return q


cases = []
for v, t, nrm in (grid(1, 128, 0), grid(2, 256, 0), grid(12, 1024, 40), grid(40, 4096, 300), grid(70, 2000, 0, -900, 300),
                  sphere(300, 18, 24), sphere(64, 6, 8, (100, -50, 20)), soup(1, 10), soup(2, 30), soup(9, 200),
                  soup(400, 1500), soup(3000, 6000)):
    cases.append({"v": v, "t": t, "n": nrm, "q": queries(v, 60, 300)})
# duplicate triangles (exact distance ties) and a degenerate one
v, t, nrm = grid(6, 600, 0)
cases.append({"v": v, "t": t + t[:18] + [0, 0, 0], "n": nrm, "q": queries(v, 40, 100)})
json.dump(cases, open(sys.argv[1], "w"))
print(len(cases), "cases")

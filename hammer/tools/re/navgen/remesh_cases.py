"""Input soups for remesh_emu.py: heightfield grids and boxes in float, with the defects the remesher's clean-up
handles (near-duplicate vertices inside / outside the 0.001 weld, degenerate triangles, fins of three triangles on one
edge, flipped triangles, disjoint pieces) and random feature edges.

    python remesh_cases.py <n> <seed> <out.json> [maxtris] [noedges]
"""
import json, random, struct, sys

NOEDGES = False
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]


def grid(R, ox, oy, oz, nx, ny, step, amp):
    v, t = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            v += [F(ox + i * step), F(oy + j * step), F(oz + R.uniform(-amp, amp))]
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            b, c, d = a + 1, a + nx + 1, a + nx + 2
            t += [a, b, d, a, d, c] if R.random() < 0.5 else [a, b, c, b, d, c]
    return v, t


def box(R, ox, oy, oz, sx, sy, sz):
    v = [F(ox + sx * (k & 1)) for k in range(8) for _ in [0]]
    v = []
    for k in range(8):
        v += [F(ox + sx * (k & 1)), F(oy + sy * (k >> 1 & 1)), F(oz + sz * (k >> 2 & 1))]
    t = [0, 2, 1, 1, 2, 3, 4, 5, 6, 5, 7, 6, 0, 1, 4, 1, 5, 4, 2, 6, 3, 3, 6, 7, 0, 4, 2, 2, 4, 6, 1, 3, 5, 3, 7, 5]
    return v, t


def case(R, maxtris):
    v, t = [], []
    for _ in range(R.randint(1, 3)):
        if R.random() < 0.6:
            pv, pt = grid(R, R.uniform(-300, 300), R.uniform(-300, 300), R.uniform(-50, 50), R.randint(1, 6),
                          R.randint(1, 6), R.choice([20, 50, 130, 260]), R.choice([0, 5, 60]))
        else:
            pv, pt = box(R, R.uniform(-300, 300), R.uniform(-300, 300), R.uniform(-50, 50), *[R.uniform(30, 400) for _ in range(3)])
        base = len(v) // 3
        v += pv
        t += [x + base for x in pt]
    nv = len(v) // 3
    # split some shared corners into near-duplicates (welded or not)
    for _ in range(R.randint(0, 6)):
        k = R.randrange(len(t))
        o = t[k]
        d = R.choice([0.0, 0.0004, 0.0009, 0.002, 0.5])
        v += [F(v[3 * o] + d), F(v[3 * o + 1]), F(v[3 * o + 2] - d)]
        t[k] = len(v) // 3 - 1
    n = len(t) // 3
    for _ in range(R.randint(0, 2)):  # flip
        i = R.randrange(n)
        t[3 * i + 1], t[3 * i + 2] = t[3 * i + 2], t[3 * i + 1]
    for _ in range(R.randint(0, 2)):  # fin on an edge
        i = R.randrange(n)
        a, b = t[3 * i], t[3 * i + 1]
        v += [F(v[3 * a] + R.uniform(-80, 80)), F(v[3 * a + 1] + R.uniform(-80, 80)), F(v[3 * a + 2] + R.uniform(20, 120))]
        t += [a, b, len(v) // 3 - 1]
    for _ in range(R.randint(0, 1)):  # degenerate
        a = R.randrange(len(v) // 3)
        t += [a, a, R.randrange(len(v) // 3)]
    t = t[:3 * maxtris]
    nv = len(v) // 3
    edges = []
    for _ in range(0 if NOEDGES else R.choice([0, 0, 3, 12])):
        i = R.randrange(len(t) // 3)
        k = R.randrange(3)
        edges.append([t[3 * i + k], t[3 * i + (k + 1) % 3]])
    return {"v": v, "t": t, "edges": edges}


if __name__ == "__main__":
    n, seed = int(sys.argv[1]), int(sys.argv[2])
    maxtris = int(sys.argv[4]) if len(sys.argv) > 4 else 400
    NOEDGES = len(sys.argv) > 5 and sys.argv[5] == "noedges"
    R = random.Random(seed)
    json.dump([case(R, maxtris) for _ in range(n)], open(sys.argv[3], "w"))

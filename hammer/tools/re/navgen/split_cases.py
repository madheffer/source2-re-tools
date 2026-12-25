# Poly split cases for merge_emu.py (fns "corners" 0x1800521d0, "cornerEdge" 0x180051cb0, "twoEdges" 0x1800507e0): a
# convex centre poly (3..6 corners, poly 1 of the set) with a triangle on each edge, the shared edges connected both
# ways (as GenerateConnections leaves them), one more unrelated poly last (index swaps on removal), and some vertex
# records not default.
#   python split_cases.py <out.json>; poly-splits.vectors.json.gz = gzip of {cases, results} (merge_emu.py, hits
#   dropped)
import json, math, random, sys
from join_cases import Scene, normal, tilted


def centre_case(rng, fn, k):
    sc = Scene()
    n = rng.choice([3, 4, 5, 6] if fn == "corners" else [3, 4, 5])  # larger parts put an edge past the 5 lists
    r = rng.uniform(8.0, 20.0)
    ph = rng.uniform(0, 2 * math.pi)
    rec = tilted(rng) if k % 3 == 1 else None
    # poly 0: an unrelated quad far away
    q = [sc.vert(200.0 + x, y, 0.0) for x, y in ((0, 0), (5, 0), (5, 5), (0, 5))]
    sc.polys.append({"count": 4, "verts": q, "normal": normal(sc.pos, q), "i44": 0, "i64": -1, "b62": 0, "b40": 0,
                     "conn": None})
    c = [sc.vert(r * math.cos(ph + 2 * math.pi * m / n) + rng.uniform(-0.5, 0.5),
                 r * math.sin(ph + 2 * math.pi * m / n) + rng.uniform(-0.5, 0.5), rng.uniform(-0.2, 0.2),
                 rec if m % 2 else None) for m in range(n)]
    sc.polys.append({"count": n, "verts": c, "normal": normal(sc.pos, c), "i44": rng.choice([0, 8]), "i64": -1,
                     "b62": rng.choice([0, 1]), "b40": rng.choice([0, 1, 2]), "conn": None})
    for m in range(n):
        a, b = c[m], c[(m + 1) % n]
        mx, my = (sc.pos[3 * a] + sc.pos[3 * b]) / 2, (sc.pos[3 * a + 1] + sc.pos[3 * b + 1]) / 2
        l = math.hypot(mx, my)
        apex = sc.vert(mx + 6.0 * mx / l, my + 6.0 * my / l, 0.0)
        t = [b, a, apex]
        sc.polys.append({"count": 3, "verts": t, "normal": normal(sc.pos, t), "i44": 0, "i64": -1, "b62": 0,
                         "b40": 0, "conn": None})
        if m < 5:  # the 0x4a8-byte list has five edge lists
            sc.link(1, m, len(sc.polys) - 1, 0)
    # one more poly after the triangles so the removal swaps a real poly into slot 1
    q = [sc.vert(300.0 + x, y, 0.0) for x, y in ((0, 0), (5, 0), (5, 5))]
    sc.polys.append({"count": 3, "verts": q, "normal": normal(sc.pos, q), "i44": 0, "i64": -1, "b62": 0, "b40": 0,
                     "conn": None})
    i, j = rng.randrange(n), rng.randrange(n)
    if k % 4:  # mostly a pair that splits; every fourth case any pair (the refusals)
        j = (i + (2 + rng.randrange(n - 3) if fn == "corners" and n > 3 else 1 + rng.randrange(n - 1))) % n
    if fn == "corners":
        args = [1, i, j]
    elif fn == "cornerEdge":
        args = [1, i, j, rng.choice([0.0, 0.25, 0.5, rng.random(), 1.0])]
    else:
        tv = lambda: rng.choice([rng.random(), rng.random(), rng.random(), 0.0, 1.0, 1e-7, 0.5])
        args = [1, i, tv(), j, tv()]
    c = sc.case("%s%d" % (fn, k), rec is not None)
    c["fn"], c["args"] = fn, args
    c["list"] = [5, len(sc.polys) - 1, 1] if k % 2 else None
    return c


if __name__ == "__main__":
    rng = random.Random(23)
    cases = [centre_case(rng, fn, k) for fn in ("corners", "cornerEdge", "twoEdges") for k in range(14)]
    json.dump(cases, open(sys.argv[1], "w"))
    print(len(cases))

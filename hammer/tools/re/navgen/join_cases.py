# Non-z-up join cases for merge_emu.py (fn "join", 0x180072b50): a connected floor (world polys, +0x64 -1) with a
# projected patch (+0x44 8, +0x64 0) beside it (bridge quads, 0x1800574d0) or above it with an edge on a markup
# volume's face (edge cuts, 0x1800722b0). Interior edges carry connection entries both ways (as GenerateConnections
# leaves them), so only the patches' boundaries are open.
#   python join_cases.py <out.json>; join-nonzup.vectors.json.gz = gzip of {cases, results} (merge_emu.py, hits dropped)
import json, math, random, struct, sys

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
ONE = "3ff0000000000000"
ZERO = "0000000000000000"


def normal(pos, vs):
    a, b, c = (pos[3 * v:3 * v + 3] for v in vs[:3])
    e1 = [b[k] - a[k] for k in range(3)]
    e2 = [c[k] - a[k] for k in range(3)]
    n = [e2[2] * e1[1] - e2[1] * e1[2], e2[0] * e1[2] - e2[2] * e1[0], e2[1] * e1[0] - e2[0] * e1[1]]
    l = math.sqrt(sum(x * x for x in n))
    return [x / l for x in n]


class Scene:
    def __init__(self):
        self.pos, self.polys, self.recs, self.markups = [], [], [], []

    def vert(self, x, y, z, rec=None):
        self.pos += [x, y, z]
        self.recs.append(rec or {"dir": None, "isDefault": True})
        return len(self.pos) // 3 - 1

    def patch(self, nx, ny, at, i44, i64, rec=None):
        """A connected nx*ny patch of quads; at(i, j) -> (x, y, z) of grid corner (i, j). CCW seen from +z."""
        idx = {}
        for j in range(ny + 1):
            for i in range(nx + 1):
                idx[i, j] = self.vert(*at(i, j), rec)
        base = len(self.polys)
        for j in range(ny):
            for i in range(nx):
                vs = [idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]]
                self.polys.append({"count": 4, "verts": vs, "normal": normal(self.pos, vs), "i44": i44, "i64": i64,
                                   "b62": 0, "b40": 0, "conn": None})
        cell = lambda i, j: base + j * nx + i
        for j in range(ny):
            for i in range(nx):
                if i + 1 < nx:
                    self.link(cell(i, j), 1, cell(i + 1, j), 3)
                if j + 1 < ny:
                    self.link(cell(i, j), 2, cell(i, j + 1), 0)
        return base

    def add_entry(self, p, e, o, oe):
        c = self.polys[p]["conn"]
        if c is None:
            c = self.polys[p]["conn"] = {"entries": [], "slots": [], "edgeLists": [[] for _ in range(5)]}
        c["slots"].append(len(c["edgeLists"][e]))
        c["edgeLists"][e].append(len(c["entries"]))
        c["entries"].append({"poly": p, "edge": e, "other": o, "otherEdge": oe, "len": ONE, "start": ZERO,
                             "mid": [ZERO] * 3, "otherLen": ONE, "otherStart": ZERO, "otherMid": [ZERO] * 3,
                             "flag": 0})

    def link(self, a, ea, b, eb):
        self.add_entry(a, ea, b, eb)
        self.add_entry(b, eb, a, ea)

    def case(self, name, recs):
        c = {"name": name, "fn": "join", "pos": self.pos, "polys": self.polys, "markups": self.markups}
        if recs:
            c["recs"] = [{"dir": r["dir"], "isDefault": r["isDefault"]} for r in self.recs]
        return c


def floor(sc, rng, n, s, ox=0.0, oy=0.0, jit=0.0, zf=None):
    def at(i, j):
        x = ox + i * s + (rng.uniform(-jit, jit) if 0 < i < n else 0)
        y = oy + j * s + (rng.uniform(-jit, jit) if 0 < j < n else 0)
        return x, y, zf(x, y) if zf else 0.0
    return sc.patch(n, n, at, 0, -1)


def tilted(rng):
    d = [rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), -1.0]
    l = math.sqrt(sum(x * x for x in d))
    return {"dir": [f32(x / l) for x in d], "isDefault": False}


def bridge_case(rng, k):
    sc = Scene()
    floor(sc, rng, 4, 10.0, jit=rng.choice([0.0, 1.5]))
    gap, rise, rows = rng.uniform(3.5, 9.0), rng.uniform(0.0, 0.8), rng.choice([1, 2, 3])
    y0, step = rng.uniform(-3, 8), rng.uniform(6.0, 12.0)
    rec = tilted(rng) if k % 2 else None
    side = k % 4
    def at(i, j):
        u, v = 40.0 + gap + i * 8.0, y0 + j * step
        z = rng.uniform(-0.3, 0.3) + rise * (u - 40.0)
        if side == 0:
            return u, v, z
        if side == 1:  # mirrored to the -x side
            return 40.0 - u, 40.0 - v, z
        if side == 2:  # above +y
            return 40.0 - v, u, z
        return v, 40.0 - u, z  # below -y
    sc.patch(2, rows, at, 8, 0, rec)
    return sc.case("bridge%d" % k, rec is not None)


def cut_case(rng, k):
    sc = Scene()
    floor(sc, rng, 6, 16.0, jit=rng.choice([0.0, 1.0]), zf=(lambda x, y: 0.02 * x) if k % 3 == 2 else None)
    ex = 48.0 + rng.choice([3.0, 4.5, 6.25, 7.0])
    h = rng.uniform(0.5, 4.0)
    y0 = rng.uniform(36.0, 44.0)
    rows, cols = rng.choice([1, 2]), rng.choice([1, 2])
    rec = tilted(rng) if k % 2 else None
    sc.patch(cols, rows, lambda i, j: (ex - (cols - i) * 6.0, y0 + j * rng.uniform(9.0, 14.0), h), 8, 0, rec)
    o = [rng.uniform(-5, 5), rng.uniform(-5, 5), rng.uniform(-3, 3)]
    lmin = [ex - o[0] + rng.uniform(-0.6, 0.6), y0 - 40.0, h + 5.0 - o[2]]  # the x face through the edge
    sc.markups.append({"localMin": [f32(x) for x in lmin], "localMax": [f32(lmin[0] + 30), f32(lmin[1] + 80),
                       f32(lmin[2] + 20)], "xform": [1, 0, 0, f32(o[0]), 0, 1, 0, f32(o[1]), 0, 0, 1, f32(o[2])],
                       "attribute": -1, "flag": 0})
    if k % 4 == 3:  # a second volume whose z face holds every edge of the patch
        sc.markups.append({"localMin": [0.0, 0.0, f32(h)], "localMax": [1.0, 1.0, f32(h + 1)],
                           "xform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], "attribute": -1, "flag": 0})
    return sc.case("cut%d" % k, rec is not None)


if __name__ == "__main__":
    rng = random.Random(11)
    cases = [bridge_case(rng, k) for k in range(12)] + [cut_case(rng, k) for k in range(16)]
    json.dump(cases, open(sys.argv[1], "w"))
    print(len(cases))

"""vphysics2.dll 20261124 RnMeshCreate 0x1801ad8a0 run in unicorn on a set of triangle soups; dumps the CRnMesh for
web/src/lib/rnbuild/mesh-create.test.ts.

    python mesh_cases.py <out.json>
"""
import json, math, random, struct, sys
from rb_emu import RbEmu, f32

RN_MESH_CREATE = 0x1801ad8a0


def grid(nx, ny, s, h, R, ox=0.0, oy=0.0):
    v, t = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            v += [f32(ox + i * s), f32(oy + j * s), f32(h(i, j, R))]
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            t += [a, a + 1, a + nx + 2, a, a + nx + 2, a + nx + 1]
    return v, t


def box(x0, y0, z0, x1, y1, z1):
    v = []
    for c in range(8):
        v += [f32(x1 if c & 1 else x0), f32(y1 if c & 2 else y0), f32(z1 if c & 4 else z0)]
    q = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    t = []
    for a, b, c, d in q:
        t += [a, b, c, a, c, d]
    return v, t


def cases():
    R = random.Random(11)
    out = []
    v, t = grid(4, 3, 32, lambda i, j, R: 0, R)
    out.append(("flat_grid", v, t, None))
    v, t = grid(24, 20, 48, lambda i, j, R: R.uniform(-20, 20), R, -512, 256)
    out.append(("terrain", v, t, None))
    v, t = grid(40, 40, 16, lambda i, j, R: 8 * math.sin(i * 0.3) * math.cos(j * 0.2), R, 1024, -2048)
    out.append(("terrain_big", v, t, None))
    out.append(("box", *box(-64, -32, 0, 64, 32, 128), None))
    # two boxes in one soup, the second's corners duplicated within the weld tolerance, plus an unused vertex
    v1, t1 = box(0, 0, 0, 16, 16, 16)
    v2, t2 = box(100, 0, 0, 132, 8, 40)
    v = v1 + v2 + [f32(x + 0.01) for x in v2[:3]] + [f32(5000), f32(5000), f32(5000)]
    t = t1 + [i + 8 for i in t2] + [16, 9, 10]
    out.append(("weld_unused", v, t, None))
    # degenerate triangles: repeated index, collinear, zero area
    v = [f32(x) for x in (0, 0, 0, 10, 0, 0, 20, 0, 0, 0, 10, 0, 10, 10, 0, 0, 0, 5)]
    t = [0, 1, 2, 0, 0, 3, 0, 1, 4, 0, 4, 3, 1, 2, 4, 0, 3, 5]
    out.append(("degenerate", v, t, None))
    out.append(("all_degenerate", [f32(x) for x in (0, 0, 0, 1, 0, 0, 2, 0, 0)], [0, 1, 2], None))
    # non-manifold: three triangles on one edge
    v = [f32(x) for x in (0, 0, 0, 0, 0, 10, 10, 0, 0, -10, 0, 0, 0, 10, 0)]
    out.append(("nonmanifold", v, [0, 1, 2, 1, 0, 3, 0, 1, 4], None))
    # random soup
    v = [f32(R.uniform(-300, 300)) for _ in range(90 * 3)]
    t = [R.randrange(90) for _ in range(120 * 3)]
    out.append(("soup", v, t, None))
    # materials
    v, t = grid(6, 5, 20, lambda i, j, R: R.uniform(0, 4), R)
    out.append(("materials", v, t, [R.randrange(4) for _ in range(len(t) // 3)]))
    # a sphere (closed)
    v, t = [], []
    n, m = 12, 8
    v += [f32(0), f32(0), f32(60)]
    for j in range(1, m):
        th = math.pi * j / m
        for i in range(n):
            ph = 2 * math.pi * i / n
            v += [f32(60 * math.sin(th) * math.cos(ph)), f32(60 * math.sin(th) * math.sin(ph)), f32(60 * math.cos(th))]
    v += [f32(0), f32(0), f32(-60)]
    for i in range(n):
        t += [0, 1 + i, 1 + (i + 1) % n]
    for j in range(m - 2):
        for i in range(n):
            a, b = 1 + j * n + i, 1 + j * n + (i + 1) % n
            t += [a, a + n, b, b, a + n, b + n]
    last = 1 + (m - 1) * n
    for i in range(n):
        t += [last, 1 + (m - 2) * n + (i + 1) % n, 1 + (m - 2) * n + i]
    out.append(("sphere", v, t, None))
    # closed-test cases (0x1801673a0 → GJK 0x18037a1c0): inside out, interpenetrating, a torus, a pinched shape
    v, t = box(-10, -20, -30, 40, 50, 60)
    out.append(("box_inside_out", v, [t[i + k] for i in range(0, len(t), 3) for k in (0, 2, 1)], None))
    v1, t1 = box(0, 0, 0, 64, 64, 64)
    v2, t2 = box(32, 32, 32, 96, 96, 96)
    out.append(("boxes_overlap", v1 + v2, t1 + [i + 8 for i in t2], None))
    v2, t2 = box(64, 0, 0, 128, 64, 64)
    out.append(("boxes_face_touch", v1 + v2, t1 + [i + 8 for i in t2], None))
    v2, t2 = box(65, 0, 0, 128, 64, 64)
    out.append(("boxes_apart", v1 + v2, t1 + [i + 8 for i in t2], None))
    v, t = [], []
    n, m, R0, r0 = 16, 10, 80, 24
    for j in range(m):
        b = 2 * math.pi * j / m
        for i in range(n):
            a = 2 * math.pi * i / n
            v += [f32((R0 + r0 * math.cos(b)) * math.cos(a)), f32((R0 + r0 * math.cos(b)) * math.sin(a)),
                  f32(r0 * math.sin(b))]
    for j in range(m):
        for i in range(n):
            a, b, c, d = j * n + i, j * n + (i + 1) % n, ((j + 1) % m) * n + (i + 1) % n, ((j + 1) % m) * n + i
            t += [a, b, c, a, c, d]
    out.append(("torus", v, t, None))
    # a closed shape folded so that two non-adjacent faces touch: an hourglass of two cones meeting in a ring
    v, t = [f32(0), f32(0), f32(50), f32(0), f32(0), f32(-50)], []
    k = 10
    for i in range(k):
        a = 2 * math.pi * i / k
        v += [f32(30 * math.cos(a)), f32(30 * math.sin(a)), f32(0)]
    for i in range(k):
        t += [0, 2 + i, 2 + (i + 1) % k, 1, 2 + (i + 1) % k, 2 + i]
    out.append(("bicone", v, t, None))
    oct_ = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    v = [f32(c * 40) for p_ in oct_ for c in p_]
    t = [0, 2, 4, 2, 1, 4, 1, 3, 4, 3, 0, 4, 2, 0, 5, 1, 2, 5, 3, 1, 5, 0, 3, 5]
    out.append(("octahedron", v, t, None))
    return out


def sphere(n, m, r):
    v, t = [f32(0), f32(0), f32(r)], []
    for j in range(1, m):
        th = math.pi * j / m
        for i in range(n):
            ph = 2 * math.pi * i / n
            v += [f32(r * math.sin(th) * math.cos(ph)), f32(r * math.sin(th) * math.sin(ph)), f32(r * math.cos(th))]
    v += [f32(0), f32(0), f32(-r)]
    for i in range(n):
        t += [0, 1 + i, 1 + (i + 1) % n]
    for j in range(m - 2):
        for i in range(n):
            a, b = 1 + j * n + i, 1 + j * n + (i + 1) % n
            t += [a, a + n, b, b, a + n, b + n]
    last = 1 + (m - 1) * n
    for i in range(n):
        t += [last, 1 + (m - 2) * n + (i + 1) % n, 1 + (m - 2) * n + i]
    return v, t


def simplify_cases():
    """RnMeshCreate with options (+0x00 weld, +0x04 tolerance, +0x08 simplify threshold, +0x0c target): the
    SimplifyMesh branch 0x180386200."""
    R = random.Random(29)
    base = {c[0]: c for c in cases()}
    out = []
    for name in ("terrain", "terrain_big", "sphere", "torus", "box", "bicone", "octahedron", "weld_unused",
                 "degenerate", "nonmanifold", "soup", "materials", "flat_grid"):
        _, v, t, mats = base[name]
        for thr, tgt in ((0.5, -1), (50.0, -1), (1e6, 25), (1e6, -1)):
            out.append(("%s_s%g_%d" % (name, thr, tgt), v, t, mats, (1, -1.0, thr, tgt)))
    _, v, t, mats = base["terrain"]
    out.append(("terrain_noweld", v, t, mats, (0, -1.0, 1e6, -1)))
    out.append(("terrain_s0", v, t, mats, (1, -1.0, 0.0, -1)))
    out.append(("terrain_t0", v, t, mats, (1, -1.0, 1e6, 0)))
    out.append(("terrain_neg", v, t, mats, (1, -1.0, -3.0, -1)))
    v, t = sphere(32, 24, 100)
    out.append(("sphere_dense_s1", v, t, None, (1, -1.0, 1.0, -1)))
    out.append(("sphere_dense_s1e6", v, t, None, (1, -1.0, 1e6, -1)))
    out.append(("sphere_dense_t300", v, t, None, (1, -1.0, 1e6, 300)))
    # a fan: one centre of degree 48 (the edge sort's partition path once neighbours collapse into it)
    v, t = [f32(0), f32(0), f32(0)], []
    for i in range(48):
        a = 2 * math.pi * i / 48
        v += [f32(200 * math.cos(a)), f32(200 * math.sin(a)), f32(R.uniform(-2, 2))]
    for i in range(48):
        t += [0, 1 + i, 1 + (i + 1) % 48]
    out.append(("fan_s1e6", v, t, None, (1, -1.0, 1e6, -1)))
    out.append(("fan_s10", v, t, None, (1, -1.0, 10.0, -1)))
    # an open tube and a two-ring fan with a dense hub
    v, t = [], []
    for j in range(6):
        for i in range(36):
            a = 2 * math.pi * i / 36
            v += [f32(50 * math.cos(a)), f32(50 * math.sin(a)), f32(20 * j)]
    for j in range(5):
        for i in range(36):
            a, b = j * 36 + i, j * 36 + (i + 1) % 36
            t += [a, b, b + 36, a, b + 36, a + 36]
    out.append(("tube_s1e6", v, t, None, (1, -1.0, 1e6, -1)))
    out.append(("tube_s5", v, t, None, (1, -1.0, 5.0, -1)))
    v, t = [f32(0), f32(0), f32(0)], []
    for r in (60, 120):
        for i in range(40):
            a = 2 * math.pi * (i + 0.5 * (r == 120)) / 40
            v += [f32(r * math.cos(a)), f32(r * math.sin(a)), f32(R.uniform(-1, 1))]
    for i in range(40):
        t += [0, 1 + i, 1 + (i + 1) % 40]
        a, b, c, d = 1 + i, 1 + (i + 1) % 40, 41 + i, 41 + (i + 1) % 40
        t += [a, c, d, a, d, b]
    out.append(("hub_s1e6", v, t, None, (1, -1.0, 1e6, -1)))
    out.append(("hub_t20", v, t, None, (1, -1.0, 1e6, 20)))
    return out


def vec(e, base, off, stride_f, kind):
    n = e.i32(base + off)
    p = e.u64(base + off + 8)
    if n <= 0 or not p:
        return []
    if kind == "f":
        return e.fs(p, n * stride_f)
    if kind == "i":
        return list(struct.unpack("<%di" % (n * stride_f), e.read(p, 4 * n * stride_f)))
    if kind == "u":
        return list(struct.unpack("<%dI" % (n * stride_f), e.read(p, 4 * n * stride_f)))
    return list(e.read(p, n))


def run():
    e = RbEmu()
    res = []
    for name, v, t, mats, opts in [c + (None,) for c in cases()] + simplify_cases():
        e.reset()
        pv, pt = e.putf(v), e.put(struct.pack("<%di" % len(t), *t))
        pm = e.put(bytes(mats)) if mats else 0
        po = e.put(struct.pack("<B3xffi", *opts)) if opts else 0
        m = e.call(RN_MESH_CREATE, len(t) // 3, pt, pm, len(v) // 3, pv, 0, po)
        d = None
        if m:
            d = {"min": e.fs(m, 3), "max": e.fs(m + 0xc, 3), "nodes": vec(e, m, 0x18, 8, "u"),
                 "vertices": vec(e, m, 0x30, 3, "f"), "triangles": vec(e, m, 0x48, 3, "i"),
                 "adjacency": vec(e, m, 0x60, 3, "i"), "materials": vec(e, m, 0x90, 1, "b"),
                 "orthoAreas": e.fs(m + 0xa8, 3), "flags": e.u32(m + 0xb4), "flags2": e.u32(m + 0xb8),
                 "surfaceArea": e.f(m + 0xbc)}
        o = opts and {"weld": bool(opts[0]), "weldTol": f32(opts[1]), "simplify": f32(opts[2]), "simplifyTarget": opts[3]}
        res.append({"name": name, "vertices": v, "indices": t, "materials": mats, "options": o, "out": d})
        print(name, len(t) // 3, "->", d and (len(d["triangles"]) // 3, len(d["nodes"]) // 8, d["flags"], d["flags2"]), file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

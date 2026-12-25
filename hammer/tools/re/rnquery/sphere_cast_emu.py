"""Shape vf 0x20 sphere casts of vphysics2.dll 20261124 run in unicorn (rn_emu.py): the expected outputs of
web/src/lib/navgen/rn-query/sphere-shape-cast.ts (and through the mesh, mesh-sphere-cast.ts and the triangle sweep
tri-sphere-*.ts).

    python sphere_cast_emu.py web/src/lib/navgen/rn-query/sphere-cast.vectors.json

vf 0x20(shape, hit, start, delta, radius, max fraction): sphere 0x18024c210, capsule 0x18024f080, hull 0x180250b20
(hull +0xa8, the region SVM, left null: the GJK path 0x180253ac0), mesh 0x180242750. Shapes are laid out as in
shape_cast_emu.py. Cases are seeded: the box-cast case shapes with radii, plus random triangle soups swept from all
sides (vertex, edge and face regions, grazing and starting inside the skin).
"""
import json, math, random, struct, sys
from rn_emu import Emu, amd_rsqrt
from shape_cast_emu import hit_block, hull_setup, mesh_setup
import shape_cast_cases as C

FN = {"sphere": 0x18024c210, "capsule": 0x18024f080, "hull": 0x180250b20, "mesh": 0x180242750}
f32 = C.f32
R = random.Random(20261219)
EMU = []


def svm_setup(e, shape, c):
    """The half-edges (+0xc8 / +0xd0), the face edges (+0xe0 / +0xe8) and the CRegionSVM at +0xa8 (planes: count +0x00,
    pointer +0x08; nodes: count +0x18, pointer +0x20; an empty one runs the plane walk 0x180257fa0)."""
    hull = struct.unpack("<Q", e.read(shape + 0xc0, 8))[0]
    put = lambda data: e.put(bytes(data)) if data else 0
    e.u.mem_write(hull + 0xc8, struct.pack("<i4xQ", len(c["edges"]) // 4, put(c["edges"])))
    e.u.mem_write(hull + 0xe0, struct.pack("<i4xQ", len(c["faces"]), put(c["faces"])))
    sp, sn = c["svmPlanes"], c["svmNodes"]
    svm = e.put(b"\0" * 0x40)
    e.u.mem_write(svm, struct.pack("<i4xQ", len(sp) // 4, put(struct.pack("<%df" % len(sp), *sp))))
    e.u.mem_write(svm + 0x18, struct.pack("<i4xQ", len(sn), put(struct.pack("<%dI" % len(sn), *sn))))
    e.u.mem_write(hull + 0xa8, struct.pack("<Q", svm))


def crate():
    """The crate's compiled hull (models/cs_italy/crate/italy_wood_crate_1.vmdl, model-aggregate.vectors.json)."""
    import base64, os
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "web", "src", "lib", "navgen", "input",
                     "model-aggregate.vectors.json")
    H = json.load(open(p))["crate"]["m_parts"][0]["m_rnShape"]["m_hulls"][0]["m_Hull"]
    b = lambda o: base64.b64decode(o["$b"])
    fl = lambda o: list(struct.unpack("<%df" % (len(b(o)) // 4), b(o)))
    S = H["m_pRegionSVM"]
    return {"pts": fl(H["m_Vertices"]), "point": [f32(x) for x in H["m_vCentroid"]], "planes": fl(H["m_Planes"]),
            "edges": list(b(H["m_Edges"])), "faces": list(b(H["m_Faces"])), "svmPlanes": fl(S["m_Planes"]),
            "svmNodes": list(struct.unpack("<%dI" % (len(b(S["m_Nodes"])) // 4), b(S["m_Nodes"])))}


def svm_cases():
    H = crate()
    P = H["pts"]
    out = []
    for i in range(400):
        c = {"kind": "hull", **H, "scale": f32(R.choice([1, 1, 0.5, 2, R.uniform(0.4, 2.5)]))}
        if i % 4 == 3:  # no nodes: the plane walk 0x180257fa0
            c["svmPlanes"], c["svmNodes"] = [], []
        sc = c["scale"]
        k = R.randrange(len(P) // 3)
        tgt = [P[3 * k + j] * sc for j in range(3)]
        if i % 3 == 1:  # an edge or face point
            m = R.randrange(len(P) // 3)
            w = R.random()
            tgt = [(P[3 * k + j] * w + P[3 * m + j] * (1 - w)) * sc for j in range(3)]
        d = [R.gauss(0, 1) for _ in range(3)]
        l = math.sqrt(sum(x * x for x in d)) or 1
        dist = R.choice([60, 30, 5, 1, 0.2]) * max(sc, 0.5)
        r = f32(R.choice([0.1, 0.1, 1, 4, R.uniform(0.01, 8)]))
        start = [f32(tgt[j] - d[j] / l * dist + R.uniform(-2, 2)) for j in range(3)]
        delta = [f32(d[j] / l * dist * R.choice([1, 2, 1.5, 0.7])) for j in range(3)]
        if i % 23 == 5:
            start = [f32(R.uniform(-10, 10) * sc) for _ in range(3)]  # inside
        if i % 29 == 7:
            delta = [0.0, 0.0, 0.0]
        c.update(start=start, delta=delta, radius=r, maxf=1.0 if R.random() < 0.7 else f32(R.uniform(0.2, 1)))
        out.append(c)
    for i in range(160):  # starts within the radius of a corner or an edge (outside the box)
        c = {"kind": "hull", **H, "scale": f32(R.choice([1, 0.5, 2]))}
        if i % 4 == 3:
            c["svmPlanes"], c["svmNodes"] = [], []
        sc = c["scale"]
        k = R.randrange(len(P) // 3)
        v = [P[3 * k + j] * sc for j in range(3)]
        if i % 2:  # an edge midpoint: the neighbour corner differing in one axis
            m = min((m for m in range(len(P) // 3) if m != k),
                    key=lambda m: sum(abs(P[3 * m + j] - P[3 * k + j]) > 1e-3 for j in range(3)))
            v = [(P[3 * k + j] + P[3 * m + j]) * 0.5 * sc for j in range(3)]
        out_dir = [x / (math.sqrt(sum(y * y for y in v)) or 1) for x in v]
        r = f32(R.choice([0.5, 2, 6]))
        gap = R.choice([0.0, 0.01, 0.2, 0.6, 0.97]) * r
        start = [f32(v[j] + out_dir[j] * gap) for j in range(3)]
        d = [R.gauss(0, 1) for _ in range(3)]
        delta = [f32(x * R.choice([1, 10, 40])) for x in d]
        c.update(start=start, delta=delta, radius=r, maxf=1.0)
        out.append(c)
    pl = H["planes"]
    for i in range(360):  # touching starts: (r + 1/32) / scale off a face, near its edges and corners (t = 0 entries)
        c = {"kind": "hull", **H, "scale": 1.0}
        if i % 2:
            c["svmPlanes"], c["svmNodes"] = [], []
        k = R.randrange(len(pl) // 4)
        n, d0 = pl[4 * k:4 * k + 3], pl[4 * k + 3]
        r = f32(R.choice([0.5, 2, 6]))
        rs = f32(f32(r + 0.03125) / 1.0)
        on = [f32(R.uniform(-1.3, 1.3) * 20) for _ in range(3)]
        on = [x if abs(nk) < 0.5 else 0.0 for x, nk in zip(on, n)]
        if i >= 120:  # exactly on an edge or a corner of the face: the lateral coordinates on other planes
            for j in range(3):
                if abs(n[j]) < 0.5 and (R.random() < 0.7 or i % 3 == 0):
                    side = [m for m in range(len(pl) // 4) if abs(pl[4 * m + j]) > 0.5]
                    m = R.choice(side)
                    on[j] = f32(pl[4 * m + j] * pl[4 * m + 3])
        off = f32(d0 + rs) + R.choice([0.0, 0.0, 1e-6, -1e-6, 0.01, -0.0015, -0.0015])  # -0.0015: between r[0] and r[1]
        start = [f32(on[j] + n[j] * off) for j in range(3)]
        d = [R.gauss(0, 1) for _ in range(3)]
        dn = sum(d[j] * n[j] for j in range(3))
        d = [d[j] - (dn + abs(dn) + 0.3) * n[j] for j in range(3)]  # moving into the face
        c.update(start=start, delta=[f32(x * R.choice([1, 5, 20])) for x in d], radius=r, maxf=1.0)
        out.append(c)
    for i in range(160):  # starts off an edge (between the two faces' normals), inside r[1] but outside r[0]
        c = {"kind": "hull", **H, "scale": 1.0}
        if i % 2:
            c["svmPlanes"], c["svmNodes"] = [], []
        n_pl = len(pl) // 4
        k = R.randrange(n_pl)
        m = R.choice([j for j in range(n_pl) if abs(sum(pl[4 * k + t] * pl[4 * j + t] for t in range(3))) < 0.5])
        na, nb = pl[4 * k:4 * k + 3], pl[4 * m:4 * m + 3]
        e = [na[t] * pl[4 * k + 3] + nb[t] * pl[4 * m + 3] for t in range(3)]  # a point on the edge
        free = [t for t in range(3) if abs(na[t]) < 0.5 and abs(nb[t]) < 0.5][0]
        e[free] = R.uniform(-0.8, 0.8) * max(abs(pl[3]), 1.0)
        r = f32(R.choice([0.5, 2, 6]))
        dist = f32(r + R.choice([0.03125 - 0.0015, 0.03125 - 0.0005, 0.03125, 0.0281]))
        u = [na[t] + nb[t] for t in range(3)]
        ul = math.sqrt(sum(x * x for x in u))
        start = [f32(e[t] + u[t] / ul * dist) for t in range(3)]
        d = [R.gauss(0, 1) for _ in range(3)]
        du = sum(d[t] * u[t] for t in range(3)) / ul
        d = [d[t] - (du + abs(du) + 0.3) * u[t] / ul for t in range(3)]
        c.update(start=start, delta=[f32(x * R.choice([1, 5, 20])) for x in d], radius=r, maxf=1.0)
        out.append(c)
    return out


def run(c):
    if not EMU:
        EMU.append(Emu(rsqrt=amd_rsqrt(), dpps=True))
        from unicorn import UC_HOOK_CODE
        from unicorn.x86_const import UC_X86_REG_RIP

        def skip(uc, addr, size, data):  # the plane walk's "Cast Face %d Entry" CBufferString (a debug name)
            uc.reg_write(UC_X86_REG_RIP, addr + size)
        for a in (0x1802581b8, 0x1802581c4):
            EMU[0].u.hook_add(UC_HOOK_CODE, skip, begin=a, end=a)
    e = EMU[0]
    e.reset()
    e.call(0x1800010b0)  # the static initialiser of the identity 3x4 DAT_18055e8c0 the scaled hull support reads
    e.call(0x180001bf0)  # DAT_180469be0 = (0, 0, 1, 0), the region walk's fallback normal
    e.call(0x180001c00)  # DAT_180469b80 = 0, its first normal
    shape = e.put(b"\0" * 0x100)
    e.mat_tab = 0
    if c["kind"] == "sphere":
        e.u.mem_write(shape + 0xb8, struct.pack("<4f", *c["c"], c["r"]))
    elif c["kind"] == "capsule":
        e.u.mem_write(shape + 0xb8, struct.pack("<7f", *c["p0"], *c["p1"], c["r"]))
    elif c["kind"] == "hull":
        hull_setup(e, shape, c)
        if "edges" in c:
            svm_setup(e, shape, c)
    else:
        mesh_setup(e, shape, c)
    hit = hit_block(e)
    st = e.putf(*c["start"])
    dl = e.putf(*c["delta"])
    r = e.call(FN[c["kind"]], (shape, hit, st, dl), stack=[("f", c["radius"]), ("f", c["maxf"])]) & 0xff
    b = e.read(hit, 0x38)
    fr, px, py, pz, nx, ny, nz, f0, f1 = struct.unpack("<f3f3f2i", b[:0x24])
    sp = struct.unpack("<Q", b[0x28:0x30])[0]
    surf = None if not r else "own" if sp == shape + 0x20 else (sp - e.mat_tab) // 0x30
    return {"hit": bool(r), "fraction": fr, "point": [px, py, pz], "normal": [nx, ny, nz], "feature": [f0, f1],
            "solid": bool(b[0x30]), "surface": surf}


def soup(n):
    v, t = [], []
    for i in range(n):
        c = [R.uniform(-3, 3) for _ in range(3)]
        for _ in range(3):
            v += [f32(c[k] + R.uniform(-2.5, 2.5)) for k in range(3)]
        t += [3 * i, 3 * i + 1, 3 * i + 2]
    return v, t


def cases():
    out = []
    for c in C.cases():
        if c.get("mode") == "ray":
            continue
        c = dict(c)
        c.pop("xf", None); c.pop("ext", None)
        for k in ("p0", "p1", "c", "start", "delta"):  # the box-cast cases leave some as doubles (p0 = -h - 1)
            if k in c:
                c[k] = [f32(x) for x in c[k]]
        c["radius"] = f32(R.choice([0.1, 0.1, 0.5, R.uniform(0.01, 2)]))
        out.append(c)
    for i in range(160):
        v, t = soup(R.randint(1, 6))
        target = [f32(x) for x in v[3 * R.randrange(len(v) // 3):][:3]]
        if i % 3 == 1:  # an edge midpoint, or a face point
            a, b = R.randrange(len(v) // 3), R.randrange(len(v) // 3)
            target = [f32((v[3 * a + k] + v[3 * b + k]) * 0.5) for k in range(3)]
        d = [R.gauss(0, 1) for _ in range(3)]
        l = math.sqrt(sum(x * x for x in d)) or 1
        dist = R.choice([3, 6, 0.12, 0.05, 1])
        start = [f32(target[k] - d[k] / l * dist + R.uniform(-0.15, 0.15)) for k in range(3)]
        delta = [f32(d[k] / l * dist * R.choice([1, 2, 1.5])) for k in range(3)]
        if i % 17 == 3:
            delta = [0.0, 0.0, 0.0]
        c = {"kind": "mesh", "start": start, "delta": delta, "maxf": 1.0 if R.random() < 0.7 else f32(R.uniform(0.2, 1)),
             "radius": f32(R.choice([0.1, 0.1, 0.3, R.uniform(0.01, 1.5)])),
             "mesh": C.mesh(v, t, i % 2 == 1 and len(t) >= 6, 0, False),
             "scale": [1, 1, 1] if i % 5 else [f32(R.uniform(0.5, 2)) for _ in range(3)], "scaled": False,
             "nmat": R.choice([0, 3])}
        out.append(c)
    return out + svm_cases()


if __name__ == "__main__":
    cs = cases()
    res = []
    for c in cs:
        res.append({"case": c, "expect": run(c)})
    json.dump(res, open(sys.argv[1], "w"), separators=(",", ":"))
    print(len(res), "cases,", sum(r["expect"]["hit"] for r in res), "hits")

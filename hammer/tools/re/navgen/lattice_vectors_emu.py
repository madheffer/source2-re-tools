"""hammer.dll 20261112's lattice deformation of a vertex stream with normals and tangents, 0x180c1fe90(lattice, object
3x4, stride, count, positions, normals, tangents) (per normal 0x180c21270 → 0x180bfd030; tangents and positions inline),
in unicorn: the expected outputs of web/src/features/deformers/lattice-vectors.ts.

    python lattice_vectors_emu.py web/src/features/deformers/lattice-vectors.vectors.json
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lattice_deform_emu as L  # noqa: E402

R, F = L.R, L.F
N = 12


def unit():
    v = [R.gauss(0, 1) for _ in range(3)]
    n = sum(x * x for x in v) ** 0.5
    return [F(x / n) for x in v]


def vector(i):
    """The first ones are the branches of 0x180bfd030 and VectorNormalize: vertical, nearly vertical, zero, not unit."""
    fixed = [[0.0, 0.0, 1.0], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0], [F(0.0005), F(-0.0005), 1.0], [0.0, 0.0, 0.0], [F(1.7), F(-0.4), F(2.2)]]
    return fixed[i] if i < len(fixed) else unit()


def run(e, c):
    u = e.u
    lat = e.put(bytes(0x80))
    flat = lambda a: struct.pack("<%df" % (3 * len(a)), *[v for p in a for v in p]) if a else b"\0" * 12
    u.mem_write(lat, struct.pack("<8f", *c["xf"]))
    u.mem_write(lat + 0x20, struct.pack("<3f3ii", *c["size"], *c["counts"], c["mode"]))
    u.mem_write(lat + 0x40, struct.pack("<iiQ", len(c["points"]), len(c["points"]), e.put(flat(c["points"]))))
    u.mem_write(lat + 0x58, struct.pack("<iiQ", len(c["handles"]), len(c["handles"]), e.put(flat(c["handles"]))))
    u.mem_write(lat + 0x70, bytes([1 if c["flip"] else 0]))
    obj = e.put(struct.pack("<12f", *c["obj"]))
    p, n, t = (e.put(flat(c[k])) for k in ("verts", "normals", "tangents"))
    k = len(c["verts"])
    e.call(0x180c1fe90, lat, obj, 12, k, stack=(p, n, t))
    out = []
    for a in (p, n, t):
        v = struct.unpack("<%df" % (3 * k), bytes(u.mem_read(a, 12 * k)))
        out.append([list(v[i:i + 3]) for i in range(0, len(v), 3)])
    return out


def main(path):
    res, e = [], None
    for i in range(40):
        if i % 20 == 0:
            e = L.weld_emu.Emu()
            L.hook_dpps(e)
        c = L.case()
        c["verts"] = c["verts"][:N]
        c["normals"] = [vector(j) for j in range(N)]
        c["tangents"] = [vector(j) for j in range(N - 1, -1, -1)]
        if i == 39:
            c["counts"][1] = 0  # not valid: every stream stays (0x180c257b0 writes 0 at +0)
        pos, nrm, tan = run(e, c)
        res.append({"case": c, "pos": pos, "nrm": nrm, "tan": tan})
    with open(path, "w") as fh:
        json.dump(res, fh, separators=(",", ":"))
    print("cases", len(res))


if __name__ == "__main__":
    main(sys.argv[1])

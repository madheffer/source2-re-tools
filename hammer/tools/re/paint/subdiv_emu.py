"""hammer.dll 20261112's subdivision displacement code in unicorn on real CPolygonMesh memory (the half-edge table,
the position stream, the level bytes and the displacement blocks), nothing of the geometry mocked. Vectors for
web/src/lib/mesh/subdivision-frame.ts, subdivision-refresh.ts, sculpt-smooth.ts, subdivision-quad-fix.ts, adapt-faces.ts:
- 0x180d03d80 per corner: the displaced grid (0x180cf8690, 0x180cf9470, 0x180cf6d50);
- 0x180cfa070 per corner: that grid's normals;
- 0x180ca27f0 per corner: the cage's corner normal; 0x180cff740 per corner: the patch normal grid;
- 0x180cc7fa0 (all faces): the triangles and their corner normals (the normal stream holds the cage normals);
- 0x1808d5810 (faces, n, withNeighbours): the refresh (0x1808d51c0, 0x1808d5af0, 0x1808bbd20);
- 0x180cf7760 per corner: the smoothed target;
- 0x180d04e90 (edge A, edge B): the quad fix;
- 0x180cf4480 (faces, n): AdaptFacesToDisplacement without its operation (Begin / EndOperation, the face flags
  0x180ccf9e0 and the op ctor / dtor return at once; __chkstk 0x181593210 too), so before vf10's refresh.
- 0x1808c7020 per corner: the texcoord samples (0x1808c6ae0 patch, arc lengths).

python tools/re/paint/subdiv_emu.py   (writes web/src/lib/mesh/subdivision-f32.vectors.json; floats as float32 bits)
python tools/re/paint/subdiv_emu.py uv   (the texcoord samples only, into subdivision-uv.vectors.json)
"""
import json, os, random, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import e, fresh, skip, u  # noqa: E402

skip(0x181593210, 0x180C898F0, 0x180C96D80, 0x180CDCAA0, 0x180CCF9E0, 0x180333B40, 0x180CAA260, 0x180C89EB0)

INV = 0x3FFFFF
hnd = lambda i: struct.pack("<4I", INV if i < 0 else i | 1 << 22, 0, 0, 0)


class Mesh:
    def __init__(self, c):
        fresh()
        self.c = c
        he, p = c["he"], e.put(bytes(0x4000))
        self.p = p

        def store(n, dense, recs, at_recs, at_table, at_size):
            table = bytearray(0x18 * n)
            for i in range(n):
                struct.pack_into("<i", table, 0x18 * i, -1)
            for d, h in enumerate(dense):
                struct.pack_into("<i4xI", table, 0x18 * h, d, h | 1 << 22)
            u.mem_write(p + at_recs, struct.pack("<Q", e.put(b"".join(recs(h) for h in dense))))
            u.mem_write(p + at_table, struct.pack("<Q", e.put(bytes(table))))
            u.mem_write(p + at_size, struct.pack("<I", n))
            u.mem_write(p + at_size - 0x18, struct.pack("<I", len(dense)))
        nh = len(he["head"])
        store(len(he["out"]), he["vDense"], lambda v: hnd(he["out"][v]) + struct.pack("<i12x", he["vDense"].index(v)), 0x20, 0x38, 0x30)
        store(nh, list(range(nh)), lambda h: hnd(he["head"][h]) + hnd(he["twin"][h]) + hnd(he["next"][h]) + hnd(he["face"][h]) +
              struct.pack("<ii8x", min(h, he["twin"][h]) // 2, h), 0x58, 0x70, 0x68)
        store(len(he["first"]), he["fDense"], lambda f: hnd(he["first"][f]) + struct.pack("<i12x", f), 0x90, 0xA8, 0xA0)
        # corner k of face fi = the half-edge whose head it is; the face's first half-edge has corner 1
        self.row, self.off, o = {}, [], 0
        for fi, L in enumerate(c["faces"]):
            self.off.append(o)
            h = he["first"][he["fDense"][fi]]
            for j in range(len(L)):
                self.row[o + (j + 1) % len(L)] = h
                h = he["next"][h]
            o += len(L)
        self.n = o
        self.pos = e.put(struct.pack("<%df" % (3 * len(c["verts"])), *[x for v in c["verts"] for x in v]))
        w = lambda at, b: u.mem_write(p + at, b)
        w(0x688, struct.pack("<H", 0x0002)); w(0x8CC, b"\1"); w(0x8D8 + 8, struct.pack("<Q", self.pos))
        lv = bytearray(nh)
        ptr = [0] * nh
        for k, h in self.row.items():
            lv[h] = c["levels"][k]
            if c["disp"][k]:
                ptr[h] = e.put(struct.pack("<%df" % len(c["disp"][k]), *c["disp"][k]))
        self.ptr = ptr
        w(0x1B38, struct.pack("<Q", e.put(bytes(lv))))
        w(0x3470, struct.pack("<f", c["cos"]))
        w(0x258A, struct.pack("<H", 0x0004)); w(0x295C, b"\1")
        self.flags = p + 0x2968
        w(0x2968, struct.pack("<i4xQ", len(c["flagOf"]), e.put(struct.pack("<%dI" % len(c["flagOf"]), *c["flagOf"]))))
        w(0x1B18, struct.pack("<H", 0x0002)); w(0x1D40, b"\1"); w(0x1D58, struct.pack("<Q", e.put(struct.pack("<%dQ" % nh, *ptr))))

    def uv_samples(self, uv):
        """uv: per corner. The texcoord stream (float2) and a zero block per subdivided corner; 0x1808c7020 on each."""
        nh = len(self.c["he"]["head"])
        rows, blocks = [0.0] * (2 * nh), [0] * nh
        for k, h in self.row.items():
            rows[2 * h:2 * h + 2] = uv[k]
            if self.c["disp"][k]:
                blocks[h] = e.put(bytes(len(self.c["disp"][k]) // 3 * 8))
        w = lambda at, b: u.mem_write(self.p + at, b)
        w(0x10E0, struct.pack("<H", 0x0001)); w(0x1234, b"\1"); w(0x1240 + 8, struct.pack("<Q", e.put(struct.pack("<%df" % len(rows), *rows))))
        w(0x1B1A, struct.pack("<H", 0x0001)); w(0x1C60, b"\1"); w(0x1C78, struct.pack("<Q", e.put(struct.pack("<%dQ" % nh, *blocks))))
        out = []
        for k in range(self.n):
            h = self.row[k]
            if not blocks[h]:
                out.append(None)
                continue
            e.call(0x1808C7020, [self.p, e.put(hnd(h))])
            n = len(self.c["disp"][k]) // 3 * 2
            out.append(list(struct.unpack("<%dI" % n, e.read(blocks[h], 4 * n))))
        return out

    def disp(self):
        out = []
        for k in range(self.n):
            d, a = self.c["disp"][k], self.ptr[self.row[k]]
            out.append(list(struct.unpack("<%dI" % len(d), e.read(a, 4 * len(d)))) if d else None)
        return out

    def faces(self, fs):
        return e.put(b"".join(hnd(self.c["he"]["fDense"][f]) for f in fs))

    def edge(self, a, b):
        he = self.c["he"]
        for h in range(len(he["head"])):
            if he["head"][h] == he["vDense"][b] and he["head"][he["twin"][h]] == he["vDense"][a]:
                return e.put(hnd(min(h, he["twin"][h])))
        raise ValueError((a, b))

    def grid(self, fn, k, *mid):
        out = e.put(bytes(12 * 0x121))
        n = e.call(fn, [self.p, e.put(hnd(self.row[k])), 0, *mid[:1]] if fn == 0x180D03D80 else [self.p, e.put(hnd(self.row[k])), 0, out],
                   [out, 0, 0, 0x121] if fn == 0x180D03D80 else []) & 0xFFFFFFFF
        return list(struct.unpack("<%dI" % (3 * n), e.read(out, 12 * n))) if n else None

    def normals(self, k, g):
        if not g:
            return None
        o = e.put(bytes(4 * len(g)))
        e.call(0x180CFA070, [self.p, e.put(hnd(self.row[k])), e.put(struct.pack("<%dI" % len(g), *g)), len(g) // 3], [o])
        return list(struct.unpack("<%dI" % len(g), e.read(o, 4 * len(g))))

    def patch_normals(self, k, g):
        if not g:
            return None
        o = e.put(bytes(4 * len(g)))
        e.call(0x180CFF740, [self.p, e.put(hnd(self.row[k])), e.put(struct.pack("<%dI" % len(g), *g)), len(g) // 3], [0, o])
        return list(struct.unpack("<%dI" % len(g), e.read(o, 4 * len(g))))

    def cage(self, k):
        o = e.put(bytes(12))
        e.call(0x180CA27F0, [self.p, e.put(hnd(self.row[k])), self.flags, o])
        return list(struct.unpack("<3I", e.read(o, 12)))

    def triangles(self, cage):
        rows = [0] * (3 * len(self.c["he"]["head"]))
        for k, h in self.row.items():
            rows[3 * h:3 * h + 3] = cage[k]
        u.mem_write(self.p + 0x10DA, struct.pack("<H", 0x0002)); u.mem_write(self.p + 0x131C, b"\1")
        u.mem_write(self.p + 0x1328 + 8, struct.pack("<Q", e.put(struct.pack("<%dI" % len(rows), *rows))))
        nf = len(self.c["faces"])
        pos, nrm = e.put(bytes(0x18)), e.put(bytes(0x18))
        n = e.call(0x180CC7FA0, [self.p, self.faces(range(nf)), nf, pos], [nrm, 0, 0]) & 0xFFFFFFFF
        read = lambda v: list(struct.unpack("<%dI" % (9 * n), e.read(struct.unpack("<Q", e.read(v + 8, 8))[0], 36 * n)))
        return dict(pos=read(pos), nrm=read(nrm))


cases = json.loads(subprocess.run(["node", os.path.join(HERE, "subdiv_cases.mjs")], capture_output=True, text=True, check=True).stdout)
MESH = os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "mesh")
if sys.argv[1:] == ["uv"]:
    rnd, out = random.Random(5), []
    for c in cases:
        uv = [[struct.unpack("<f", struct.pack("<f", rnd.uniform(-3, 3)))[0] for _ in range(2)] for _ in c["levels"]]
        out.append({**{k: c[k] for k in ("name", "verts", "faces", "levels", "disp")}, "uv": uv, "samples": Mesh(c).uv_samples(uv)})
    with open(os.path.join(MESH, "subdivision-uv.vectors.json"), "w", newline="\n") as fh:
        fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
    sys.exit()
out = []
for c in cases:
    nf = len(c["faces"])
    r = {k: c[k] for k in ("name", "verts", "faces", "levels")}
    r["disp"] = c["disp"]
    ro = Mesh(c)  # these three only read
    r["grids"] = [ro.grid(0x180D03D80, k, 0) for k in range(len(c["levels"]))]
    r["normals"] = [ro.normals(k, g) for k, g in enumerate(r["grids"])]
    r["smooth"] = [ro.grid(0x180CF7760, k) for k in range(len(c["levels"]))]
    r["cos"], r["edgeFlags"] = c["cos"], c["edgeFlags"]
    r["cage"] = [ro.cage(k) for k in range(len(c["levels"]))]
    r["patch"] = [ro.patch_normals(k, g) for k, g in enumerate(r["grids"])]
    r["tris"] = ro.triangles(r["cage"])
    r["refresh"] = []
    for fs, wn in ((list(range(nf)), 1), ([0], 1), (list(range(nf)), 0)):
        m = Mesh(c)
        e.call(0x1808D5810, [m.p, m.faces(fs), len(fs), wn])
        r["refresh"].append(dict(faces=fs, neighbours=wn, disp=m.disp()))
    r["quad"] = []
    for fi in range(nf):
        L = c["faces"][fi]
        if len(L) != 4 or not c["levels"][Mesh(c).off[fi]]:
            continue
        for s in (0, 1):
            A, B = [L[s], L[s + 1]], [L[s + 2], L[(s + 3) % 4]]
            m = Mesh(c)
            e.call(0x180D04E90, [m.p, m.edge(*A), m.edge(*B)])
            r["quad"].append(dict(A=A, B=B, disp=m.disp()))
        if len(r["quad"]) >= 4:
            break
    m = Mesh(c)
    fs = list(range(min(nf, 2)))
    e.call(0x180CF4480, [m.p, m.faces(fs), len(fs)])
    r["adapt"] = dict(faces=fs, verts=list(struct.unpack("<%dI" % (3 * len(c["verts"])), e.read(m.pos, 12 * len(c["verts"])))), disp=m.disp())
    out.append(r)
    print(c["name"], "done")
with open(os.path.join(MESH, "subdivision-f32.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")

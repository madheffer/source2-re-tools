"""IslandRemoval (stage 31 and the extra stage) vectors: navsystem.dll 20261124's 0x180070780 run in unicorn.

    python island_emu.py <out.json> [count] [seed]

Each scene's polys first get their connections from the dll's own GenerateConnections 0x18006ea50 (as addjumps_emu.py
does); that state is the case's input. Then 0x180070780(proc, out, in, allHulls, params) runs with:
  - IPhysics2 (DAT_180138960) vf 0x190 a stub both sides compute alike (`stub_dist`, mirrored in
    web/src/lib/navgen/stages/island-removal-vectors.test.ts): the gap between the axis-aligned boxes of the first
    point set under the 3x4 float matrix (rdx) and of the second, max over the axes, 0 when they meet. The harness
    checks the second transform is DAT_1800ff930 (identity) and the first count 8;
  - DAT_180139ed0 written as the identity CTransform (origin 0, scale 1, q (0, 0, 0, 1)), as its initializers
    0x180004240 / 0x180004200 leave it; navsystem's own GJK 0x1800a3060 runs for the allHulls pass;
  - Warning / DevMsg recorded by format string.
Input object: +0x30 attributes (0x80 each, name at +0x40), +0x60 ladders (0x28), +0x78 walkable seeds (3 floats),
+0x90 markup volumes (0x50, pack_markup), +0xc0 nav links (start, end: 6 floats). Processor +0x88: LadderConnect's
entries (7 ints), as many as the input's ladders (LadderConnect always runs before the stage).
Out: {input polys, polys, links, msgs, hits}.
"""
import json, random, struct, sys
from nav_emu import pack_markup, unpack_poly_conn
from stageb_emu import StageEmu, setup
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RSP

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
PHYS_PTR, IDENT_XF, IDENT_M = 0x180138960, 0x180139ed0, 0x1800ff930
MARKS = {0x1800a3060: "gjk", 0x18006e5f0: "flood", 0x180050240: "dropEntry", 0x180078360: "markupTest",
         0x180078490: "boxTest"}


def stub_dist(m, a, b):
    """The gap between the boxes of `a` under m (x' = m0 x + m1 y + m2 z + m3 …, doubles) and of `b`; f32."""
    ta = [[m[4 * r] * p[0] + m[4 * r + 1] * p[1] + m[4 * r + 2] * p[2] + m[4 * r + 3] for r in range(3)] for p in a]
    gap = 0.0
    for k in range(3):
        lo1, hi1 = min(p[k] for p in ta), max(p[k] for p in ta)
        lo2, hi2 = min(p[k] for p in b), max(p[k] for p in b)
        gap = max(gap, lo2 - hi1, lo1 - hi2)
    return f32(gap)


def run(case):
    e = StageEmu()
    msgs = []
    for imp in e.nav.DIRECTORY_ENTRY_IMPORT:
        for i in imp.imports:
            if i.name in (b"Warning", b"DevMsg", b"Msg"):
                kind = i.name.decode()

                def log(uc, kind=kind):
                    fmt = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RCX), 200)).split(b"\0")[0].decode()
                    msgs.append([kind, fmt])
                    e.ret(uc, 0)
                e.u.mem_write(i.address, struct.pack("<Q", e.stub(log)))
    proc, vd, polys = setup(e, case)
    e.call(0x18006ea50, proc, polys, 0, ("d", 1.0), ("d", 1.5), ("d", 0.5), ("d", 0.75), 1, ("d", 0.5), 1)
    inp = [unpack_poly_conn(e, b) for b in e.read_utlvec(polys, 0x88)]
    calls = [0]

    def dist(uc):
        m = struct.unpack("<12f", bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 48)))
        pa, na = uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9) & 0xffffffff
        sp = uc.reg_read(UC_X86_REG_RSP)
        xb, pb, nb = struct.unpack("<QQi", bytes(uc.mem_read(sp + 0x28, 20)))
        assert na == 8 and xb == IDENT_M, (na, hex(xb))
        a = [struct.unpack("<3f", bytes(uc.mem_read(pa + 12 * k, 12))) for k in range(na)]
        b = [struct.unpack("<3f", bytes(uc.mem_read(pb + 12 * k, 12))) for k in range(nb)]
        calls[0] += 1
        d = stub_dist(m, a, b)
        from unicorn.x86_const import UC_X86_REG_XMM0
        uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", struct.pack("<f", d))[0])
        e.ret(uc, 0)
    pvt = e.put(b"\0" * 0x190 + struct.pack("<Q", e.stub(dist)) + b"\0" * 0x100)
    e.u.mem_write(PHYS_PTR, struct.pack("<Q", e.put(struct.pack("<Q", pvt))))
    e.u.mem_write(IDENT_XF, struct.pack("<8f", 0, 0, 0, 1, 0, 0, 0, 1))
    inp_obj = struct.unpack("<Q", e.rd(proc + 8, 8))[0]

    def vec(off, elems):
        data = e.put(b"".join(elems)) if elems else 0
        e.u.mem_write(inp_obj + off, struct.pack("<iiQ", len(elems), len(elems), data))
    vec(0x30, [b"\0" * 0x40 + n.encode().ljust(0x40, b"\0") for n in case["attributes"]])
    vec(0x60, [struct.pack("<10f", *l["top"], *l["bottom"], *l["normal"], 32.0) for l in case["ladders"]])
    vec(0x78, [struct.pack("<3f", *s) for s in case["seeds"]])
    vec(0x90, [pack_markup(m) for m in case["markups"]])
    vec(0xc0, [struct.pack("<6f", *l["start"], *l["end"]) for l in case["navLinks"]])
    links = case["links"]
    e.utlvec_at(proc + 0x88, [struct.pack("<7i", *l["top"], *l["bottom"]) for l in links], 0x1c)
    params = e.put(b"\0" * 0x58 + bytes([case["skip"]]) + b"\0" * 0x27)
    from unicorn import UC_HOOK_CODE
    hits = {v: 0 for v in MARKS.values()}
    for a, name in MARKS.items():
        e.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, n: hits.__setitem__(n, hits[n] + 1), user_data=name,
                     begin=a, end=a)
    out = e.utlvec([], 0x88)
    e.call(0x180070780, proc, out, polys, case["allHulls"], params, timeout_us=120_000_000)
    hits["dist"] = calls[0]
    ls = [list(struct.unpack("<7i", b)) for b in e.read_utlvec(proc + 0x88, 0x1c)]
    return {"input": inp, "polys": [unpack_poly_conn(e, b) for b in e.read_utlvec(out, 0x88)],
            "links": [{"top": l[:4], "bottom": l[4:]} for l in ls], "msgs": msgs, "hits": hits}


def quad(pos, polys, x0, y0, x1, y1, z, b40):
    base = len(pos) // 3
    pos.extend([x0, y0, z, x1, y0, z, x1, y1, z, x0, y1, z])
    polys.append({"count": 4, "verts": [base, base + 1, base + 2, base + 3], "normal": [0.0, 0.0, 1.0], "b40": b40})


def scene(rng):
    """Islands of connected quads (a grid each, far apart), some floors a few units over another island's quads (they
    overlap in 2D and touch within 4 but do not connect), the seeds and links that reach some of them."""
    pos, polys, centers = [], [], []
    for isl in range(rng.randint(1, 5)):
        ox, oy, z = isl * 400.0, rng.choice([0.0, 0.0, 300.0]), rng.choice([0.0, 0.0, 64.0])
        size = rng.choice([32.0, 48.0])
        for i in range(rng.randint(1, 3)):
            for j in range(rng.randint(1, 2)):
                x0, y0 = ox + i * size, oy + j * size
                quad(pos, polys, x0, y0, x0 + size, y0 + size, z, rng.choice([0, 0, 0, 0, 1, 2]))
                centers.append([x0 + size / 2, y0 + size / 2, z])
        if rng.random() < 0.5:  # a floor just over this island (2..6 units up, offset): 2D overlap, may touch
            dz = rng.choice([2.0, 3.0, 4.0, 5.0, 6.0])
            x0, y0 = ox + rng.choice([0.0, 8.0, 16.0]), oy + rng.choice([0.0, 8.0])
            quad(pos, polys, x0, y0, x0 + size, y0 + size, z + dz, rng.choice([0, 0, 0, 1]))
            centers.append([x0 + size / 2, y0 + size / 2, z + dz])
    attrs = ["NONAV", "WALKABLESEED", "AVOID"]
    seeds = [[f32(c[0] + rng.uniform(-10, 10)), f32(c[1] + rng.uniform(-10, 10)), f32(c[2] + rng.uniform(-30, 30))]
             for c in rng.sample(centers, rng.randint(0, min(2, len(centers))))]
    if rng.random() < 0.2:
        seeds.append([5000.0, 5000.0, 0.0])  # reaches nothing
    markups = []
    for c in rng.sample(centers, rng.randint(0, min(2, len(centers)))):
        w = rng.choice([4.0, 20.0])
        markups.append({"localMin": [-w, -w, -2.0], "localMax": [w, w, 2.0],
                        "xform": [1.0, 0.0, 0.0, f32(c[0]), 0.0, 1.0, 0.0, f32(c[1]), 0.0, 0.0, 1.0, f32(c[2])],
                        "attribute": rng.choice([1, 1, 0, 2, -1])})
    nav = []
    for _ in range(rng.randint(0, 2)):
        a, b = rng.choice(centers), rng.choice(centers)
        if rng.random() < 0.15:
            b = [9000.0, 9000.0, 0.0]  # no poly near the end
        nav.append({"start": [f32(a[0]), f32(a[1]), f32(a[2] + 4)], "end": [f32(b[0]), f32(b[1]), f32(b[2] + 4)]})
    n = len(polys)
    ladders, links = [], []
    for _ in range(rng.randint(0, 2)):
        ladders.append({"top": [0.0, 0.0, 100.0], "bottom": [0.0, 0.0, 0.0], "normal": [1.0, 0.0, 0.0]})
        pick = lambda: rng.choice([-1, -1, rng.randrange(n)])
        links.append({"top": [pick() for _ in range(4)], "bottom": [pick() for _ in range(3)]})
    return {"pos": pos, "polys": polys, "attributes": attrs, "seeds": seeds, "markups": markups, "navLinks": nav,
            "ladders": ladders, "links": links, "allHulls": rng.choice([0, 1, 1]), "skip": 1 if rng.random() < 0.05 else 0}


if __name__ == "__main__":
    out_path = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 31)
    cases = []
    for k in range(count):
        c = scene(rng)
        c["result"] = run(c)
        r = c["result"]
        print(k, len(c["polys"]), "->", len(r["polys"]), "polys", len(r["msgs"]), "msgs", r["hits"], flush=True)
        cases.append(c)
    json.dump(cases, open(out_path, "w"))

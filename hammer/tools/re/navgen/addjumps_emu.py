"""AddJumps (stage 28) vectors: navsystem.dll 20261124's 0x18006b160 run in unicorn.

    python addjumps_emu.py <out.json> [count] [seed]

Each scene's polys first get their connections from the dll's own GenerateConnections 0x18006ea50 (stage 24, run the
way stageb_emu.py does); that state is the case's input. Then 0x18006b160 runs with:
  - IPhysics2 (DAT_180138960) vf 0x1e8 a stub that records its arguments (a, b, radius, fifth) and hands out a fake hull
    whose +0x14 holds its index (vf 0x220, the free, does nothing);
  - world vf 0x580 a stub both sides compute alike (`stub_sweep`, mirrored in
    web/src/lib/navgen/stages/add-jumps.test.ts): the cylinder's box (±radius in x / y, a.z..b.z above the point)
    swept from the first transform's position to the second's against axis-aligned boxes, slab entry time in
    doubles, written as f32 to the result's fraction (+0x10). It also checks the transforms (w 1, identity rotation),
    the shape (type 4 at +0x28, the hull's fields copied), the query and the last argument (0);
  - nav_gen_jump_connection_min_overlap_ratio (DAT_180134b40 → +0x58) set per case.
Out: {input polys, polys (with conn), sweeps, cylinders}.
"""
import json, math, random, struct, sys
from nav_emu import pack_positions, pack_poly_conn, unpack_poly_conn
from stageb_emu import StageEmu, setup
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RSP, \
    UC_X86_REG_XMM3

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
QUERY = struct.pack("<QQQiiiiHHI", 0x3021, 0, 0, -1, -1, -1, -1, 0, 0, 0x100ffff) + bytes([4])
CONVAR_PTR, PHYS_PTR = 0x180134b40, 0x180138960
MARKS = {0x18006b6a3: "markOwn", 0x18006b6c9: "markOther", 0x1800732bf: "blocked", 0x18006c2cb: "kept",
         0x18006c1aa: "lowerDrop", 0x18006c2af: "reachScan"}


def stub_sweep(obs, cyl, s, t):
    a, b, r = cyl
    best = 1.0
    d = [t[k] - s[k] for k in range(3)]
    for o in obs:
        lo = [o[0] - r, o[1] - r, o[2] - b[2]]
        hi = [o[3] + r, o[4] + r, o[5] - a[2]]
        t0, t1, hit = 0.0, 1.0, True
        for k in (0, 1, 2):
            if d[k] == 0.0:
                if not (s[k] > lo[k] and s[k] < hi[k]):
                    hit = False
                    break
            else:
                ta, tb = (lo[k] - s[k]) / d[k], (hi[k] - s[k]) / d[k]
                if ta > tb:
                    ta, tb = tb, ta
                if ta > t0:
                    t0 = ta
                if tb < t1:
                    t1 = tb
                if t0 >= t1:
                    hit = False
                    break
        if hit and t0 < best:
            best = t0
    return f32(best)


def pack_hull(h):
    b = bytearray(0x48)
    struct.pack_into("<B3xfifB3xfB3xffiffff", b, 0, 1, h["radius"], -1, h["height"], 0, h["shortHeight"], 0,
                     h["crawlHeight"], h["maxClimb"], 50, h["maxJumpDownDist"], h["maxJumpHorizDistBase"],
                     h["maxJumpUpDist"], 0.0)
    return bytes(b)


def run(case):
    e = StageEmu()
    for imp in e.nav.DIRECTORY_ENTRY_IMPORT:
        for i in imp.imports:
            if i.name and (i.name in (b"Msg", b"Warning", b"DevMsg") or b"DevMsg" in i.name):
                e.u.mem_write(i.address, struct.pack("<Q", e.stub(lambda uc: e.ret(uc, 0))))
    proc, vd, polys = setup(e, case)
    e.call(0x18006ea50, proc, polys, 0, ("d", 1.0), ("d", 1.5), ("d", 0.5), ("d", 0.75), 1, ("d", 0.5), 1)
    inp = [unpack_poly_conn(e, b) for b in e.read_utlvec(polys, 0x88)]
    cyls, hulls, sweeps = [], [], [0]

    def cylinder(uc):
        pa, pb = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)
        r = struct.unpack("<f", struct.pack("<I", uc.reg_read(UC_X86_REG_XMM3) & 0xffffffff))[0]
        fifth = struct.unpack("<Q", bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RSP) + 0x28, 8)))[0]
        a = list(struct.unpack("<3f", bytes(uc.mem_read(pa, 12))))
        b = list(struct.unpack("<3f", bytes(uc.mem_read(pb, 12))))
        cyls.append({"a": a, "b": b, "radius": r, "fifth": fifth})
        h = e.put(b"\0" * 0x14 + struct.pack("<i", len(hulls)) + bytes(range(0x18, 0x80)))
        hulls.append((a, b, r))
        e.ret(uc, h)

    def sweep(uc):
        res, xa, xb = (uc.reg_read(r) for r in (UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        sp = uc.reg_read(UC_X86_REG_RSP)
        shape, q, last = struct.unpack("<QQQ", bytes(uc.mem_read(sp + 0x28, 24)))
        sb = bytes(uc.mem_read(shape, 0x29))
        hid = struct.unpack_from("<i", sb, 0)[0]
        hull_bytes = bytes(range(0x18, 0x80))
        assert sb[0x28] == 4 and sb[4:0x18] == hull_bytes[0:0x14], sb.hex()
        assert sb[0x18:0x20] == hull_bytes[0x78 - 0x18:0x80 - 0x18] and sb[0x20:0x24] == hull_bytes[0x70 - 0x18:0x74 - 0x18]
        qb = bytes(uc.mem_read(q, 0x32))
        assert qb[:0x31] == QUERY and qb[0x31] & 0x3f == 0x09 and last & 0xff == 0, (qb.hex(), last)
        ta, tb = (struct.unpack("<8f", bytes(uc.mem_read(x, 32))) for x in (xa, xb))
        assert ta[3:] == (1.0, 0.0, 0.0, 0.0, 1.0) and tb[3:] == (1.0, 0.0, 0.0, 0.0, 1.0), (ta, tb)
        uc.mem_write(res + 0x10, struct.pack("<f", stub_sweep(case["obs"], hulls[hid], ta[:3], tb[:3])))
        sweeps[0] += 1
        e.ret(uc, res)
    pvt = e.put(b"\0" * 0x1e8 + struct.pack("<Q", e.stub(cylinder)) + b"\0" * 0x30 +
                struct.pack("<Q", e.stub(lambda uc: e.ret(uc, 0))) + b"\0" * 0x40)
    e.u.mem_write(PHYS_PTR, struct.pack("<Q", e.put(struct.pack("<Q", pvt))))
    e.u.mem_write(CONVAR_PTR, struct.pack("<Q", e.put(b"\0" * 0x58 + struct.pack("<f", case["ratio"]) + b"\0" * 8)))
    wvt = e.put(b"\0" * 0x580 + struct.pack("<Q", e.stub(sweep)))
    world = e.put(struct.pack("<Q", wvt) + b"\0" * 0x38)
    e.u.mem_write(proc + 0x10, struct.pack("<Q", world))
    inp_obj = struct.unpack("<Q", e.rd(proc + 8, 8))[0]
    e.u.mem_write(inp_obj + 400, bytes([case["hull"]]))
    hv = e.put(b"".join(pack_hull(h) for h in case["hulls"]))
    params = e.put(b"\0" * 0x40 + struct.pack("<iiQ", len(case["hulls"]), 0, hv) + b"\0" * 0x40)
    from unicorn import UC_HOOK_CODE
    hits = {v: 0 for v in MARKS.values()}
    for a, name in MARKS.items():
        e.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, n: hits.__setitem__(n, hits[n] + 1), user_data=name,
                     begin=a, end=a)
    e.call(0x180001000)  # the static initializer of the identity quaternion 0x180143570 (0, 0, 0, 1) 0x180072ef0 reads
    e.call(0x18006b160, proc, polys, params, timeout_us=120_000_000)
    return {"input": inp, "polys": [unpack_poly_conn(e, b) for b in e.read_utlvec(polys, 0x88)], "sweeps": sweeps[0],
            "cylinders": cyls, "hits": hits}


def quad(pos, polys, x0, y0, x1, y1, z, rng, b40):
    base = len(pos) // 3
    pos.extend([x0, y0, z, x1, y0, z, x1, y1, z, x0, y1, z])
    polys.append({"count": 4, "verts": [base, base + 1, base + 2, base + 3], "normal": [0.0, 0.0, 1.0], "b40": b40})


def scene(rng):
    pos, polys, obs = [], [], []
    size = rng.choice([32.0, 48.0, 64.0])
    nx, ny = rng.randint(2, 4), rng.randint(1, 3)
    levels = [0.0, 0.0, rng.choice([30.0, 64.0, 128.0]), rng.choice([150.0, 200.0, rng.uniform(20, 280)])]
    for i in range(nx):
        for j in range(ny):
            if rng.random() < 0.15:
                continue
            z = rng.choice(levels)
            x0, y0 = i * size, j * size
            x1 = x0 + size * rng.choice([1.0, 1.0, 0.5])
            quad(pos, polys, x0, y0, x1, y0 + size, z, rng, rng.choice([0, 0, 0, 1, 2]))
            if rng.random() < 0.3:  # a floor under or over it (balconies: jumps that land where others start)
                z2 = rng.choice([l for l in levels if l != z] or [z + 100.0])
                quad(pos, polys, x0, y0, x0 + size, y0 + size, z2, rng, rng.choice([0, 0, 1]))
    if not polys:
        quad(pos, polys, 0.0, 0.0, size, size, 0.0, rng, 0)
    for _ in range(rng.randint(0, 3)):
        x, y, z = rng.uniform(0, nx * size), rng.uniform(0, ny * size), rng.choice(levels)
        w = rng.uniform(2, 20)
        obs.append([x - w, y - w, z, x + w, y + w, z + rng.uniform(5, 120)])
    return pos, polys, obs


def hull(rng):
    return {"radius": f32(rng.choice([16.0, 15.0, 8.0])), "height": f32(rng.choice([72.0, 71.0])),
            "shortHeight": f32(rng.choice([54.0, 35.5])), "crawlHeight": f32(rng.choice([32.0, 17.5])),
            "maxClimb": f32(rng.choice([18.0, 17.5])), "maxJumpDownDist": f32(rng.choice([240.0, 100.0, 300.0])),
            "maxJumpHorizDistBase": f32(rng.choice([64.0, 100.0, 32.0])),
            "maxJumpUpDist": f32(rng.choice([0.0, 0.0, 64.0, 10.0]))}


if __name__ == "__main__":
    out_path = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 28)
    cases = []
    for k in range(count):
        pos, polys, obs = scene(rng)
        hs = [hull(rng) for _ in range(rng.choice([1, 2]))]
        c = {"pos": pos, "polys": polys, "obs": obs, "hulls": hs, "hull": rng.randrange(len(hs)),
             "ratio": f32(rng.choice([0.1, 0.1, 1.0, 0.5]))}
        c["result"] = run(c)
        r = c["result"]
        nin = sum(len(p["conn"]["entries"]) if p["conn"] else 0 for p in r["input"])
        nout = sum(len(p["conn"]["entries"]) if p["conn"] else 0 for p in r["polys"])
        print(k, len(polys), "polys, conns", nin, "->", nout, "sweeps", r["sweeps"], r["hits"], flush=True)
        cases.append(c)
    json.dump(cases, open(out_path, "w"))

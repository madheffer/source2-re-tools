"""ClipPolysToHullClearance (stage 23) vectors: navsystem.dll 20261124's 0x1800544e0 run in unicorn.

    python clearance_emu.py <out.json> [count] [seed]

The hull trace 0x18004b370 (world vf 0x558, ported and checked on its own in rn-query/) is hooked to a stub both sides
compute alike in doubles (`stub_trace`, mirrored in web/src/lib/navgen/stages/hull-clearance.test.ts): axis-aligned
boxes, swept in x / y by a square of half width `radius`, hit when the box's z range overlaps
[start.z + maxClimb, start.z + height]; the result's fraction (+0x34) is that entry time as f32. So the vectors check
the stage's own code (control flow, probes, splits, clips, the vertex data it appends) bit for bit.
Each case: {pos, polys, obs, maxClimb, radius, height, debug} -> {pos, recs, polys, traces}.
"""
import json, math, random, struct, sys
from nav_emu import NavEmu, pack_poly, unpack_poly, pack_positions, unpack_positions
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RSP, UC_X86_REG_XMM3)

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
TRACE = 0x18004b370
MARKS = {0x18005473e: "nonReducing", 0x180055c6e: "noClearPoint", 0x180054f1e: "unblocked", 0x18005526d: "midSearch",
         0x18005c1f4: "midSameEdge", 0x180053e9a: "lenSameEdge", 0x180055633: "splitFront", 0x1800556d8: "splitTooSmall",
         0x1800557e8: "offsetFailed", 0x180055b2d: "clipEliminated", 0x180055b17: "clipped"}


def stub_trace(obs, s, e, mc, r, h):
    best = 1.0
    lo_z, hi_z = s[2] + mc, s[2] + h
    for o in obs:
        if not (lo_z < o[5] and hi_z > o[2]):
            continue
        t0, t1, hit = 0.0, 1.0, True
        for k in (0, 1):
            lo, hi, d = o[k] - r, o[k + 3] + r, e[k] - s[k]
            if d == 0.0:
                if not (s[k] > lo and s[k] < hi):
                    hit = False
                    break
            else:
                ta, tb = (lo - s[k]) / d, (hi - s[k]) / d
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


def run(case):
    e = NavEmu()
    for imp in e.nav.DIRECTORY_ENTRY_IMPORT:
        for i in imp.imports:
            if i.name in (b"Msg", b"Warning", b"DevMsg"):
                e.u.mem_write(i.address, struct.pack("<Q", e.stub(lambda uc: e.ret(uc, 0))))
    n_tr = [0]

    def trace(uc, addr, size, data):
        res, ps, pe = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8))
        sp = uc.reg_read(UC_X86_REG_RSP)
        mc = struct.unpack("<f", struct.pack("<I", uc.reg_read(UC_X86_REG_XMM3) & 0xffffffff))[0]
        r, h = struct.unpack("<ff", bytes(uc.mem_read(sp + 0x28, 4)) + bytes(uc.mem_read(sp + 0x30, 4)))
        s = struct.unpack("<3d", bytes(uc.mem_read(ps, 24)))
        t = struct.unpack("<3d", bytes(uc.mem_read(pe, 24)))
        uc.mem_write(res + 0x34, struct.pack("<f", stub_trace(case["obs"], s, t, mc, r, h)))
        n_tr[0] += 1
        e.ret(uc, res)
    e.u.hook_add(UC_HOOK_CODE, trace, begin=TRACE, end=TRACE)
    hits = {v: 0 for v in MARKS.values()}
    for a, name in MARKS.items():
        e.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, n: hits.__setitem__(n, hits[n] + 1), user_data=name,
                     begin=a, end=a)
    vd = e.put(b"\0" * 0x40)
    e.utlvec_at(vd, pack_positions(case["pos"]), 0x18)
    e.utlvec_at(vd + 0x18, [], 0x10)
    inp = e.utlvec([pack_poly(p) for p in case["polys"]], 0x88)
    out = e.utlvec([], 0x88)
    world = e.put(b"\0" * 0x10)
    e.call(0x1800544e0, out, inp, vd, world, ("d", case["maxClimb"]), ("d", case["radius"]), ("d", case["height"]),
           case["debug"], timeout_us=60_000_000)
    return {"pos": unpack_positions(e.read_utlvec(vd, 0x18)), "nrecs": len(e.read_utlvec(vd + 0x18, 0x10)),
            "polys": [unpack_poly(b) for b in e.read_utlvec(out, 0x88)], "traces": n_tr[0], "hits": hits}


def scene(rng):
    pos, polys = [], []
    for _ in range(rng.randint(1, 4)):
        cx, cy, z = rng.uniform(-200, 200), rng.uniform(-200, 200), rng.choice([0.0, 0.0, 12.0, rng.uniform(-30, 30)])
        rad = rng.choice([20.0, 48.0, 96.0, 160.0, rng.uniform(10, 220)])
        k = rng.randint(3, 6)
        a0 = rng.uniform(0, 2 * math.pi)
        tilt = rng.choice([0.0, 0.0, 0.0, 0.15])
        base = len(pos) // 3
        for j in range(k):
            a = a0 + 2 * math.pi * j / k + rng.uniform(-0.2, 0.2) * (2 * math.pi / k)
            x, y = cx + rad * math.cos(a), cy + rad * math.sin(a)
            pos.extend([x, y, z + tilt * (x - cx)])
        nz = 1.0 / math.sqrt(1 + tilt * tilt)
        polys.append({"count": k, "verts": list(range(base, base + k)), "normal": [-tilt * nz, 0.0, nz],
                      "b40": rng.choice([0, 0, 1]), "b62": rng.choice([0, 2]), "i64": rng.choice([-1, 3])})
    obs = []
    for _ in range(rng.randint(0, 6)):
        p = polys[rng.randrange(len(polys))]
        v = p["verts"][rng.randrange(p["count"])]
        x, y = pos[3 * v] + rng.uniform(-60, 60), pos[3 * v + 1] + rng.uniform(-60, 60)
        w, d = rng.choice([4.0, 16.0, 40.0, rng.uniform(2, 120)]), rng.choice([4.0, 16.0, 40.0, rng.uniform(2, 120)])
        z0 = rng.choice([-100.0, 0.0, 10.0, 40.0, 80.0])
        obs.append([x - w, y - d, z0, x + w, y + d, z0 + rng.choice([5.0, 30.0, 200.0])])
    return pos, polys, obs


if __name__ == "__main__":
    out_path = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 23)
    cases = []
    for k in range(count):
        pos, polys, obs = scene(rng)
        c = {"pos": pos, "polys": polys, "obs": obs, "maxClimb": f32(rng.choice([18.0, 17.5, 0.0])),
             "radius": f32(rng.choice([16.0, 15.0, 4.0, 32.0])), "height": f32(rng.choice([72.0, 54.0, 36.0])),
             "debug": rng.choice([0, 0, 1])}
        c["result"] = run(c)
        r = c["result"]
        print(k, len(polys), "->", len(r["polys"]), "verts", len(pos) // 3, "->", len(r["pos"]) // 3, "traces",
              r["traces"], flush=True)
        cases.append(c)
    json.dump(cases, open(out_path, "w"))
    tot = {}
    for c in cases:
        for k, v in c["result"]["hits"].items():
            tot[k] = tot.get(k, 0) + (1 if v else 0)
    print("cases reaching each branch:", tot)

"""LadderConnect (stage 30) vectors: navsystem.dll 20261124's 0x1800732d0 run in unicorn.

    python ladder_emu.py <out.json> [count] [seed]

The world ray cast (IVPhysics2World vf 0x4f8 -> CRnWorld 0x1801f4ad0, ported and checked on its own in rn-query/) is a
fake world whose vtable +0x4f8 is a stub both sides compute alike (`stub_ray`, mirrored in
web/src/lib/navgen/stages/ladder-connect.test.ts): axis-aligned boxes, slab entry time in doubles of the float
start / delta, written as f32 to the result's fraction (+0x34). The stub also checks the query the finder 0x18006e170
builds. DevMsg lines are formatted here with Python's % (C printf %g / %d).
Each case: {pos, polys, ladders, obs, stale} -> {links, msgs, rays}.
"""
import json, math, random, struct, sys
from nav_emu import NavEmu, pack_poly, pack_positions
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RSP)

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
PRUNE = 0x18007385d  # a bottom find more than 71 above its poly
QUERY = struct.pack("<QQQiiiiHHI", 0x3021, 0, 0, -1, -1, -1, -1, 0, 0, 0x100ffff) + bytes([4])


def stub_ray(obs, s, d):
    best = 1.0
    for o in obs:
        t0, t1, hit = 0.0, 1.0, True
        for k in (0, 1, 2):
            lo, hi = o[k], o[k + 3]
            if d[k] == 0.0:
                if not (s[k] > lo and s[k] < hi):
                    hit = False
                    break
            else:
                ta, tb = (lo - s[k]) / d[k], (hi - s[k]) / d[k]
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
    msgs = []
    d64 = lambda v: struct.unpack("<d", struct.pack("<Q", v))[0]

    def devmsg(uc):
        fmt = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RCX), 200)).split(b"\0")[0].decode()
        rdx, r8, r9 = (uc.reg_read(r) for r in (UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        sp = uc.reg_read(UC_X86_REG_RSP)
        if fmt.startswith("ERROR: Unable"):
            a4 = struct.unpack("<d", bytes(uc.mem_read(sp + 0x28, 8)))[0]
            msgs.append(fmt % (struct.unpack("<i", struct.pack("<I", rdx & 0xffffffff))[0], d64(r8), d64(r9), a4))
        else:
            msgs.append(fmt % (d64(rdx), d64(r8), d64(r9)))
        e.ret(uc, 0)
    for imp in e.nav.DIRECTORY_ENTRY_IMPORT:
        for i in imp.imports:
            if i.name in (b"Msg", b"Warning"):
                e.u.mem_write(i.address, struct.pack("<Q", e.stub(lambda uc: e.ret(uc, 0))))
            elif i.name in (b"DevMsg", b"?DevMsg@@YAXPEBDZZ"):
                e.u.mem_write(i.address, struct.pack("<Q", e.stub(devmsg)))
    n_ray = [0]

    def ray(uc):
        res, ps, pd = (uc.reg_read(r) for r in (UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        sp = uc.reg_read(UC_X86_REG_RSP)
        q = struct.unpack("<Q", bytes(uc.mem_read(sp + 0x28, 8)))[0]
        qb = bytes(uc.mem_read(q, 0x32))
        assert qb[:0x31] == QUERY and qb[0x31] & 0x3f == 0x09, qb.hex()
        assert struct.unpack("<f", bytes(uc.mem_read(res + 0x34, 4)))[0] == 1.0
        s = struct.unpack("<3f", bytes(uc.mem_read(ps, 12)))
        d = struct.unpack("<3f", bytes(uc.mem_read(pd, 12)))
        uc.mem_write(res + 0x34, struct.pack("<f", stub_ray(case["obs"], s, d)))
        n_ray[0] += 1
        e.ret(uc, 0)
    vt = e.put(b"\0" * 0x4f8 + struct.pack("<Q", e.stub(ray)))
    world = e.put(struct.pack("<Q", vt) + b"\0" * 0x38)
    lad = b"".join(struct.pack("<10f", *l["top"], *l["bottom"], *l["normal"], l["width"]) for l in case["ladders"])
    inp = e.put(b"\0" * 0x60 + struct.pack("<iiQ", len(case["ladders"]), 0, e.put(lad) if lad else 0) + b"\0" * 0x100)
    proc = e.put(b"\0" * 0xc0)
    e.u.mem_write(proc + 8, struct.pack("<QQ", inp, world))
    e.utlvec_at(proc + 0x18, pack_positions(case["pos"]), 0x18)
    e.utlvec_at(proc + 0x30, [], 0x10)
    e.utlvec_at(proc + 0x88, [struct.pack("<7i", *([5] * 7)) for _ in range(case["stale"])], 0x1c)
    polys = e.utlvec([pack_poly(p) for p in case["polys"]], 0x88)
    pruned = [0]
    e.u.hook_add(UC_HOOK_CODE, lambda uc, a, n, d: pruned.__setitem__(0, pruned[0] + 1), begin=PRUNE, end=PRUNE)
    e.call(0x1800732d0, proc, polys, timeout_us=60_000_000)
    links = [list(struct.unpack("<7i", b)) for b in e.read_utlvec(proc + 0x88, 0x1c)]
    return {"links": links, "msgs": msgs, "rays": n_ray[0], "pruned": pruned[0]}


def quad(pos, polys, x0, y0, w, d, z, rng):
    base = len(pos) // 3
    pos.extend([x0, y0, z, x0 + w, y0, z + rng.choice([0.0, 0.0, 3.0]), x0 + w, y0 + d, z, x0, y0 + d, z])
    k = rng.choice([4, 4, 4, 3])
    polys.append({"count": k, "verts": list(range(base, base + k)), "normal": [0.0, 0.0, 1.0],
                  "b40": rng.choice([0, 0, 0, 1, 2, 3])})


def scene(rng):
    pos, polys, ladders, obs = [], [], [], []
    hi = rng.choice([96.0, 128.0, 160.0, 260.0, 330.0, rng.uniform(40, 340)])
    for z in (0.0, hi):
        for _ in range(rng.randint(2, 7)):
            quad(pos, polys, rng.uniform(-150, 100), rng.uniform(-150, 100), rng.uniform(16, 120),
                 rng.uniform(16, 120), z + rng.uniform(-6, 6), rng)
    if rng.random() < 0.15:
        polys.append({"count": 0, "verts": [], "normal": [0.0, 0.0, 1.0]})
    for _ in range(rng.randint(1, 4)):
        a = rng.choice([0.0, math.pi / 2, math.pi, -math.pi / 2, rng.uniform(-math.pi, math.pi)])
        n = [f32(math.cos(a)), f32(math.sin(a)), f32(rng.choice([0.0, 0.0, 0.0, 0.1]))]
        x, y = rng.uniform(-120, 120), rng.uniform(-120, 120)
        ladders.append({"top": [f32(x), f32(y), f32(hi + rng.uniform(-10, 10))],
                        "bottom": [f32(x), f32(y), f32(rng.choice([rng.uniform(-8, 20), rng.uniform(72, 100)]))],
                        "normal": n,
                        "width": f32(rng.choice([16.0, 32.0]))})
    for _ in range(rng.randint(0, 5)):
        x, y, z = rng.uniform(-150, 150), rng.uniform(-150, 150), rng.choice([0.0, 20.0, hi - 20, hi])
        w = rng.uniform(4, 40)
        obs.append([x - w, y - w, z, x + w, y + w, z + rng.uniform(5, 80)])
    return pos, polys, ladders, obs


if __name__ == "__main__":
    out_path = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 30)
    cases = []
    for k in range(count):
        pos, polys, ladders, obs = scene(rng)
        c = {"pos": pos, "polys": polys, "ladders": ladders, "obs": obs, "stale": rng.choice([0, 0, 2, 6])}
        c["result"] = run(c)
        r = c["result"]
        print(k, len(polys), "polys", len(ladders), "ladders", r["links"], len(r["msgs"]), "msgs", r["rays"], "rays", r["pruned"], "pruned",
              flush=True)
        cases.append(c)
    json.dump(cases, open(out_path, "w"))

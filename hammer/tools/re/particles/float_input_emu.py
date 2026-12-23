"""Run particles 20261124's float input evaluator in unicorn: the setup 0x18005b350 and the evaluate 0x18005ad30, over
random inputs of every type web/src/features/particle-sim/float-input.ts reads and every map type, on fake collections.
Writes the inputs and the result bits for float-input-map.test.ts.

    python float_input_emu.py <out.json> [collections] [cases per collection]
"""
import json, random, struct, sys
from emu_base import *

INP, EV, FN, VT, STUB, DEF, DEFP, CVAR, SNAP, CTX = (HEAP + 0x40_0000 + 0x1000 * k for k in range(10))
# two functions whose vf 0xd0 answers 0 (an operator) and 2 (an initializer)
for k, v in ((0, 0), (1, 2)):
    u.mem_write(STUB + 0x10 * k, b"\xb8" + struct.pack("<I", v) + b"\xc3")
    u.mem_write(VT + 0x400 * k, struct.pack("<Q", STUB + 0x10 * k) * 0x40); u.mem_write(FN + 0x100 * k, struct.pack("<Q", VT + 0x400 * k))
put(0x1805ea640, [0, 1, 2, 3])  # static init 0x180008fc0
u.mem_write(0x18065ac10, struct.pack("<Q", CVAR))
i32 = lambda a, v: u.mem_write(a, struct.pack("<i", v))
u64 = lambda a, v: u.mem_write(a, struct.pack("<Q", v))
R = random.Random(20261223)
r3 = lambda s: [F(R.uniform(-s, s)) for _ in range(3)]
TYPES = [-1, 0, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 15, 19, 20, 21, 22, 23, 24, 25, 26, 27]
SCALARS = [1, 3, 4, 7, 10, 11, 12, 16, 18]


def collection():
    c = Collection()
    B, n = c.BASE, R.randint(1, 11)
    t, dt = F(R.uniform(0.05, 6)), R.choice([0.0, F(0.01), F(0.1), F(R.uniform(0.001, 0.2))])
    put(B + 0x50, [t]); put(B + 0x64, [dt]); i32(B + 0x74, n)
    endcap = R.random() < 0.5; et = F(R.uniform(0, t))
    u.mem_write(B + 0x8c1, bytes([0x40 if endcap else 0])); put(B + 0x5c, [et])
    dist = R.choice([-1.0, F(R.uniform(0, 900))]); put(B + 0x8c8, [dist])
    ver = R.choice([8, 11, 12, 14]); i32(DEF + 8, ver); u64(DEFP, DEF); u64(B + 0x18, DEFP)
    before, earlier = R.choice([0, 0, 3]), R.choice([0, 0, 7, 40]); i32(B + 0x94, before); i32(B + 0x88, earlier)
    level = R.randint(0, 3); i32(CVAR + 0x58, level)
    cps = []
    for i in range(4):
        e = c.CPS + 0xe0 * i; pos = r3(200); prev = R.choice([pos, r3(200)]); ch = R.choice([-1.0, F(R.uniform(0, t))])
        c.cp(i, pos, prev=prev); put(e + 0x94, [ch])
        u64(e + 0x78, SNAP + 0x40 if i % 2 else 0); cps.append([pos, prev, ch, 0])
    snap = R.randint(0, 500); u64(SNAP + 0x40, SNAP + 0x80); i32(SNAP + 0x80 + 0x9e0, snap)
    for i in range(4): cps[i][3] = snap if i % 2 else 0
    cur, init = {}, {}
    xyz = [r3(100) for _ in range(n)]
    cur[0] = xyz; cur[2] = [[F(x + R.uniform(-5, 5)) for x in p] for p in xyz]; cur[21] = [r3(1) for _ in range(n)]
    init[0] = [r3(100) for _ in range(n)]; init[21] = [r3(1) for _ in range(n)]
    cur[8] = [F(R.uniform(0, t)) for _ in range(n)]
    for a in SCALARS:
        for d in (cur, init): d[a] = [float(R.randint(0, 4095)) if a == 11 else F(R.uniform(0 if a != 4 else -9, 9)) for _ in range(n)]
    cur[1] = [R.choice([0.0, F(R.uniform(0.05, 5)), F(R.uniform(0.05, 5))]) for _ in range(n)]
    for d, tb, sb in ((init, 0x4c8, 0x650), (cur, 0x2d8, 0x460)):
        for a, v in d.items():
            at = c.attr(a, 3 if isinstance(v[0], list) else 1, v)
            if a == 11: u.mem_write(at, struct.pack('<%di' % n, *map(int, v)))
            if tb != 0x2d8:
                u64(B + tb + 8 * a, struct.unpack("<Q", u.mem_read(B + 0x2d8 + 8 * a, 8))[0]); u.mem_write(B + sb + a, bytes([12 if isinstance(v[0], list) else 4]))
    return dict(n=n, time=t, dt=dt, endcap=endcap, endcapTime=et, dist=dist, version=ver, before=before + earlier, level=level, cps=cps,
                cur={k: v for k, v in cur.items()}, init={k: v for k, v in init.items()})


def curve():
    k = R.choice([0, 1, 2, 2, 3, 3, 4, 6]); xs = sorted(F(R.uniform(0, 1.5)) for _ in range(k))
    if k > 2 and R.random() < 0.3: xs[1] = xs[2]
    for i in range(1, k): xs[i] = max(xs[i], F(xs[i - 1] + F(0.0001)))  # the load's 0x18036fb70
    keys = [[x, F(R.uniform(-3, 3)), F(R.uniform(-5, 5)), F(R.uniform(-5, 5))] for x in xs]
    lo = F(R.uniform(-4, 0)); return keys, [0.0, lo], [R.choice([1.0, 1.0, 0.0, F(R.uniform(0.2, 3)), F(R.uniform(0.2, 3))]), F(lo + R.uniform(0.5, 7))]


def one(col, ty, mp):
    u.mem_write(INP, bytes(0x178)); u.mem_write(EV, bytes(0x140))
    f = dict(type=ty, map=mp, literal=F(R.uniform(-5, 5)), cp=R.randint(0, 3), attr=R.choice(SCALARS), vattr=R.choice([0, 21]), comp=R.randint(0, 2),
             reverse=R.random() < 0.3, lod=[F(R.uniform(0, 9)) for _ in range(4)], fallback=F(R.uniform(0, 99)), loop=int(R.random() < 0.35), mult=F(R.uniform(-3, 3)),
             in0=F(R.uniform(-1, 1)), in1=F(R.uniform(0.5, 9)), out0=F(R.uniform(-5, 5)), out1=F(R.uniform(-5, 5)),
             notch=[F(R.uniform(-1, 3)), F(R.uniform(-1, 6)), F(R.uniform(-9, 9)), F(R.uniform(-9, 9))], round=R.choice([-1, 0, 1, 2]),
             rmode=R.choice([0, 0, 1]), flip=R.random() < 0.4, rmin=F(R.uniform(-5, 5)), rmax=F(R.uniform(-5, 5)), seeds=[R.randint(0, 4095), R.randint(0, 9999), R.randint(-2**31, 2**31 - 1), 0x11 * R.randint(0, 9)],
             bias=R.randint(0, 2), biasp=F(R.uniform(-1.1, 1.1)), compare=F(R.uniform(0.1, 4)))
    if R.random() < 0.1: f["in0"] = f["in1"]
    if R.random() < 0.05: f["in1"] = 0.0
    i32(INP + 0x10, ty); i32(INP + 0x14, mp); put(INP + 0x18, [f["literal"]]); i32(INP + 0x60, f["cp"]); i32(INP + 0x64, f["attr"]); i32(INP + 0x68, f["vattr"])
    i32(INP + 0x6c, f["comp"]); u.mem_write(INP + 0x70, bytes([f["reverse"]])); put(INP + 0x98, f["lod"]); put(INP + 0xf0, [f["fallback"]]); i32(INP + 0xf8, f["loop"])
    put(INP + 0xfc, [f["mult"], f["in0"], f["in1"], f["out0"], f["out1"]] + f["notch"]); i32(INP + 0x120, f["round"]); i32(INP + 0x124, f["bias"])
    put(INP + 0x128, [f["biasp"]]); put(INP + 0x170, [f["compare"]])
    put(INP + 0x74, [f["rmin"], f["rmax"]]); u.mem_write(INP + 0x7c, bytes([f["flip"]])); i32(INP + 0x84, f["rmode"]); i32(INP + 0x88, 0x20)
    seed, counter, slot, c918 = f["seeds"]
    i32(CTX + 0x20, slot); i32(Collection.BASE + 0x914, seed); i32(Collection.BASE + 0x910, counter); i32(Collection.BASE + 0x918, c918)
    if mp == 4:
        keys, lo, hi = curve(); f["curve"] = [keys, lo, hi]
        i32(INP + 0x130, len(keys)); u64(INP + 0x138, INP + 0x400)
        for k, v in enumerate(keys): put(INP + 0x400 + 16 * k, v)
        put(INP + 0x130 + 0x30, lo + hi)
    init = R.random() < 0.3; mode = R.choice([1, 1, 1, 0]); n = col["n"]
    first = R.randrange(n); cnt = min(n - first, 4 - first % 4)
    if mode == 0: first, cnt, init = 0, 1, False
    if ty == 26 and f["reverse"] and mode: first = R.randrange(min(n, 4)); cnt = min(n, 4) - first  # a range that starts at particle 0
    ety = {22: 21, 24: 23}.get(ty, ty) if init else ty
    i32(EV + 0x60, -1); i32(EV + 0x64, -1); i32(EV + 0x68, mode); i32(EV + 0x70, ety)
    call(0x18005b350, EV, INP)
    call(0x18005ad30, EV, INP, FN + (0x100 if init else 0), Collection.BASE, (CTX, 0, first, cnt))
    at, step = struct.unpack("<QI", u.mem_read(EV, 12))
    f.update(init=init, mode=mode, first=first, out=get(at, cnt), drawn=struct.unpack("<i", u.mem_read(Collection.BASE + 0x910, 4))[0] - counter)
    return f


ncol, ncase = int(sys.argv[2]) if len(sys.argv) > 2 else 24, int(sys.argv[3]) if len(sys.argv) > 3 else 60
out = []
for _ in range(ncol):
    c = collection(); cs = []
    for k in range(ncase): cs.append(one(c, R.choice(TYPES), R.choice([0, 1, 2, 3, 4, 4, 4, 5, 6, 7, 8, 9, -1])))
    out.append(dict(col=c, cases=cs))
json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
print(ncol, "collections", ncol * ncase, "cases")

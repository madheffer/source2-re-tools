"""Run particles 20261124's vector initializers through their own vf 0x120 (0x1800a0e60: pieces, then vf 0x110 / 0x118)
in unicorn: C_INIT_InitVec (0x1801713c0, 0x180171bd0), C_INIT_PositionOffset (0x1801391e0, 0x180139bb0) and
C_INIT_VelocityRandom (0x18013d230, its box part: both speeds 0), with random vector inputs, on a fake collection.
Writes the inputs and the result bits for initializers-vec.test.ts.

    python init_emu.py <out.json> [cases]
"""
import json, random, struct, sys
from emu_base import *

OBJ, DEF, DEFP, SEED, ARENA, POOL = (HEAP + 0x40_0000 + 0x1_0000 * k for k in range(6))
VT = {"InitVec": 0x1804f7ff0, "PositionOffset": 0x1804eadc8, "VelocityRandom": 0x1804ec388}


def static_inits():
    """The C++ initializers that only copy constants (no call, no branch), in the order of the dll's own table 0x180467a08:
    some read what an earlier one wrote (0x180008db0 fills what 0x180008d70 copies into the identity transform)."""
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    md, n = Cs(CS_ARCH_X86, CS_MODE_64), 0
    for i in range(429):
        a = struct.unpack("<Q", u.mem_read(0x180467a08 + 8 * i, 8))[0]
        for x in md.disasm(bytes(u.mem_read(a, 0x400)), a):
            if x.mnemonic == "ret": call(a); n += 1; break
            if x.mnemonic[0] == "j" or x.mnemonic in ("call", "int3"): break
    return n


static_inits()
native_dpps()
i32 = lambda a, *v: u.mem_write(a, struct.pack("<%di" % len(v), *v))
byte = lambda a, v: u.mem_write(a, bytes([v]))
u64 = lambda a, v: u.mem_write(a, struct.pack("<Q", v))
R = random.Random(20261224)
LO, HI = 0x4e0, 0xbb8
for a, src, dst in ((0x180171e94, 2, 3), (0x180171f5b, 2, 1), (0x18017201b, 2, 1), (0x1801720e1, 2, 3), (0x1801722ed, 2, 3)): native_sse(a, 0x52, src, dst)
r3 = lambda s: [F(R.uniform(-s, s)) for _ in range(3)]


def quat_axes():
    q = [R.gauss(0, 1) for _ in range(4)]; n = sum(x * x for x in q) ** 0.5; x, y, z, w = (v / n for v in q)
    return ([F(1 - 2 * (y * y + z * z)), F(2 * (x * y + z * w)), F(2 * (x * z - y * w))], [F(2 * (x * y - z * w)), F(1 - 2 * (x * x + z * z)), F(2 * (y * z + x * w))],
            [F(2 * (x * z + y * w)), F(2 * (y * z - x * w)), F(1 - 2 * (x * x + y * y))])


def float_input(at):
    ty = R.choice([0, 2, 2, 26, 4, 12]) if R.random() < 0.9 else 0
    f = dict(type=ty, literal=F(R.uniform(-5, 5)), rmin=F(R.uniform(-5, 5)), rmax=F(R.uniform(-5, 5)), rmode=R.randint(0, 1), flip=R.random() < 0.3, attr=3)
    if ty == 12: f["type"] = 0
    u.mem_write(at, bytes(0x178)); i32(at + 0x10, f["type"], 0); put(at + 0x18, [f["literal"]]); i32(at + 0x64, f["attr"])
    put(at + 0x74, [f["rmin"], f["rmax"]]); byte(at + 0x7c, f["flip"]); i32(at + 0x84, f["rmode"]); i32(at + 0x88, 0); put(at + 0xfc, [1.0])
    return f


def vec_input(at, zero=False):
    v = dict(type=R.choice([0, 3, 7, 11, 11, 12, 13, 15, 15, 16]), literal=r3(9), attr=R.choice([0, 21]), scale=r3(2), cp=R.randint(0, 3), cpscale=r3(2),
             in0=F(R.uniform(-3, 0)), in1=F(R.uniform(0.5, 4)), out0=r3(9), out1=r3(9), rmin=r3(9), rmax=r3(9))
    if zero: v.update(type=0, literal=[0.0, 0.0, 0.0])
    u.mem_write(at, bytes(0x6d8)); i32(at + 0x10, v["type"]); put(at + 0x14, v["literal"]); i32(at + 0x6c, v["attr"]); put(at + 0x70, v["scale"]); i32(at + 0x7c, v["cp"])
    put(at + 0x84, v["cpscale"]); v["comps"] = [float_input(at + o) for o in (0xa8, 0x220, 0x398)]; v["interp"] = float_input(at + 0x510)
    put(at + 0x688, [v["in0"], v["in1"]] + v["out0"] + v["out1"]); put(at + 0x6c0, v["rmin"] + v["rmax"])
    return v


def world():
    """A fake collection with random particles, control points and stream state: what a function runs on."""
    c = Collection(); B = c.BASE
    # the thread's stack allocator the float ranges take their memory from (TLS +0x1980: pointer, bytes left, count, start, end)
    u.mem_write(TLS + 0x198c, b"\x01"); u64(TLS + 0x1980, ARENA); u64(ARENA, POOL); u64(ARENA + 8, 0x4_0000); u64(ARENA + 16, 0); u64(ARENA + 0x18, POOL); u64(ARENA + 0x20, POOL + 0x4_0000)
    first, n = R.randint(0, 9), R.choice([1, 3, 6, 15, 16, 17, 21, 24]); count = first + n
    t, dt, prev = F(R.uniform(1, 6)), F(R.uniform(0.01, 0.1)), F(R.uniform(0.01, 0.1))
    put(B + 0x50, [t]); put(B + 0x64, [dt, prev]); i32(B + 0x74, count)
    i32(DEF + 8, 14); u64(DEFP, DEF); u64(B + 0x18, DEFP)
    seed, counter, earlier = R.randint(0, 4095), R.randint(0, 9999), R.choice([0, 7, 40])
    i32(B + 0x910, counter, seed, 0); i32(B + 0x88, earlier, 0, 0, 0); i32(SEED, *[1234] * 0x20)
    cps = []
    for i in range(4):
        e = c.CPS + 0xe0 * i; pos = r3(200); (fw, le, up), (pf, pl, pu) = quat_axes(), quat_axes()
        c.cp(i, pos, fw, le, up); put(e + 0x3c, pf); put(e + 0x48, pu); put(e + 0x54, pl); cps.append([pos, fw, le, up, pf, pl, pu])
    at, cur = {}, {}
    for a in (0, 2, 21): cur[a] = [r3(100) for _ in range(count)]; at[a] = c.attr(a, 3, cur[a])
    cur[3] = [F(R.uniform(0, 9)) for _ in range(count)]; at[3] = c.attr(3, 1, cur[3])
    cur[8] = [F(t - dt) if R.random() < 0.5 else F(R.uniform(0, t)) for _ in range(count)]; at[8] = c.attr(8, 1, cur[8])
    cur[11] = [R.randint(0, 4095) for _ in range(count)]; at[11] = c.attr(11, 1, cur[11]); i32(at[11], *cur[11])
    return c, at, dict(first=first, n=n, time=t, dt=dt, prevDt=prev, sysSeed=seed, counter=counter, earlier=earlier, cps=cps, cur=cur)


def one(cls):
    c, at, w = world(); B = c.BASE
    u.mem_write(OBJ, bytes(0x2000)); u64(OBJ, VT[cls]); k = dict(cls=cls)
    if cls == "InitVec":
        k.update(input=vec_input(OBJ + 0x1e8), out=R.choice([0, 21, 21]), method=R.randint(0, 5), unit=R.random() < 0.5, prev=R.random() < 0.5)
        i32(OBJ + 0x8c0, k["out"], k["method"]); byte(OBJ + 0x8c8, k["unit"]); byte(OBJ + 0x8c9, k["prev"])
    elif cls == "PositionOffset":
        k.update(lo=vec_input(OBJ + 0x1e8), hi=vec_input(OBJ + 0x8c0), local=R.random() < 0.5, scaled=R.random() < 0.5, evenly=R.random() < 0.4, seed=R.choice([-1, -1, 5, 700]), cp=R.randint(0, 3))
        x = OBJ + 0xf98; i32(x + 0x10, 2); byte(x + 0x5a, 1); i32(x + 0x5c, k["cp"])
        byte(OBJ + 0x1000, k["local"]); byte(OBJ + 0x1001, k["scaled"]); byte(OBJ + 0x1004, k["evenly"]); i32(OBJ + 0x1008, k["seed"])
    else:
        k.update(lo=vec_input(OBJ + LO, R.random() < 0.3), hi=vec_input(OBJ + HI, R.random() < 0.3), ignore=R.random() < 0.5, evenly=R.random() < 0.4, seed=R.choice([-1, 5]), cp=R.randint(0, 3))
        i32(OBJ + 0x1e8, k["cp"]); byte(OBJ + 0x1290, k["ignore"]); byte(OBJ + 0x1294, k["evenly"]); i32(OBJ + 0x1298, k["seed"])
        for f in (0x1f0, 0x368): put(OBJ + f + 0xfc, [1.0])
    call(0x1800a0e60, OBJ, B, w["first"], w["n"], (0, SEED))
    outs = [k["out"]] if cls == "InitVec" else [0]
    if 2 not in outs: outs.append(2)
    k.update(w, outs=outs, res=[c.read_attr(at[a], 3, w["first"] + w["n"])[w["first"]:] for a in outs],
             drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"])
    return k


if __name__ == "__main__":
    out = [one(c) for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 30) for c in VT]
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":")); print(len(out), "cases")

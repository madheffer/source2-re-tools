"""Run particles 20261124's C_OP_CollideWithSelf apply (vf 0x118 = 0x1800e9b00) in unicorn on random particle sets;
writes the vectors for web/src/features/particle-sim/constraints-self.test.ts.

    python self_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

The per-particle float inputs are stubbed at their fills: m_flRadiusScale per block (FUN_1800e7250 at 0x1800e9b7e,
4 floats a block) and per particle (FUN_18005b290 at 0x1800e9e36, 1 float a particle), m_flMinimumSpeed
(FUN_18005ac70 at 0x1800e9d00, its first 4 floats); the gate reads the speed input's type (+0x368) and literal
(+0x370). The one rsqrtps (0x1800e9f61) runs natively.
"""
import json, random, struct, sys
from emu_base import F, Collection, call, native_sse, put, u, SCR
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RIP

native_sse(0x1800e9f61, 0x52, 0, 2)
OP, CTX, SCALES, MINS = SCR + 0x1000, SCR, SCR + 0x4000, SCR + 0x6000


def skip(addr, fn):
    def h(uc, a, s, d):
        fn(uc); uc.reg_write(UC_X86_REG_RIP, a + 5)
    u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)


def buf(ptr, zero40=False):
    def w(uc):
        rc = uc.reg_read(UC_X86_REG_RCX)
        uc.mem_write(rc, struct.pack("<QI", ptr, 1))
        if zero40: uc.mem_write(rc + 0x40, bytes(8))
    return w


skip(0x1800e9b7e, buf(SCALES, True)); skip(0x1800e9d00, buf(MINS)); skip(0x1800e9e36, buf(SCALES))
random.seed(13)
out = []
for case in range(300):
    col = Collection()
    dt = F(random.choice([0.0, 1 / 60, random.uniform(0.001, 0.1)]))
    put(col.BASE + 0x64, [dt])
    gtype, glit = random.choice([0, 0, 1]), F(random.choice([0.0, random.uniform(0, 300)]))
    u.mem_write(OP, bytes(0x500)); u.mem_write(OP + 0x368, struct.pack("<i", gtype)); put(OP + 0x370, [glit])
    n = random.choice([1, 2, 4, 5, 9, 16])
    blocks = (n + 3) // 4
    spread = random.choice([5, 30, 200])
    xyz = [[F(random.uniform(-spread, spread)) for _ in range(3)] for _ in range(4 * blocks)]
    if case % 5 == 0 and n > 1: xyz[1] = list(xyz[0])
    prev = [[F(x + random.uniform(-10, 10)) for x in p] for p in xyz]
    rad = [F(random.choice([0.0, random.uniform(0, 20)])) for _ in range(4 * blocks)]
    sc = [F(random.choice([1.0, random.uniform(0, 2)])) for _ in range(4 * blocks)]
    mins = [F(random.uniform(0, 200)) for _ in range(4)]
    put(SCALES, sc); put(MINS, mins)
    ax = col.attr(0, 3, xyz); col.attr(2, 3, prev); col.attr(3, 1, rad)
    u.mem_write(col.BASE + 0x74, struct.pack("<i", 4 * blocks))
    u.mem_write(CTX, struct.pack("<iiQQ", 0, blocks, 0, 0))
    r = call(0x1800e9b00, OP, col.BASE, CTX) & 0xff
    out.append({"dt": dt, "gated": gtype != 0 or glit > 0, "xyz": xyz, "prev": prev, "rad": rad, "sc": sc, "mins": mins,
                "out": col.read_attr(ax, 3, 4 * blocks), "ret": r})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(c["ret"] for c in out))

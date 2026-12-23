"""Run particles 20261124's C_OP_PlanarConstraint apply (vf 0x118 = 0x1800ebae0, with its kernel 0x180102910, the CP
rotate 0x1800e7330, VectorNormalize 0x180052250 and CP position 0x180053cd0) in unicorn on random planes and
particles, both code paths (m_bUseOldCode) and both distance modes; writes the vectors for
web/src/features/particle-sim/constraints-planar.test.ts.

    python planar_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

The float inputs are stubbed at their call sites: m_flMaximumDistanceToCP's evaluation (0x1800ebbc7) leaves a pointer
to the literal, and the per-particle m_flRadiusScale fills (0x1800ec1db, 0x1800ec4ad, 0x1800ec680) hand back one
float per particle; the stack-allocator frees they pair with are skipped. The one rsqrtps (0x1800ec748) runs natively.
"""
import json, math, random, struct, sys
from emu_base import F, Collection, call, get, native_sse, put, u, SCR, IMP, XMM
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RBP, UC_X86_REG_RCX, UC_X86_REG_RIP, UC_X86_REG_RAX

native_sse(0x1800ec748, 0x52, 2, 3)
OP, VT, CTX, MAXV, SCALES = SCR + 0x1000, SCR + 0x3000, SCR, SCR + 0x200, SCR + 0x4000
u.mem_write(VT + 0xd0, struct.pack("<Q", IMP + 0x800))
u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: uc.reg_write(UC_X86_REG_RAX, 0), begin=IMP + 0x800, end=IMP + 0x800)


def skip(addr, fn=None):
    def h(uc, a, s, d):
        if fn: fn(uc)
        uc.reg_write(UC_X86_REG_RIP, a + 5)
    u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)


skip(0x1800ebbc7, lambda uc: uc.mem_write(uc.reg_read(UC_X86_REG_RBP) + 0x60, struct.pack("<Q", MAXV)))
fill = lambda uc: uc.mem_write(uc.reg_read(UC_X86_REG_RCX), struct.pack("<QI", SCALES, 1))
for a in (0x1800ec1db, 0x1800ec4ad, 0x1800ec680): skip(a, fill)
for a in (0x1800ec1b9, 0x1800ec406, 0x1800ec656, 0x1800ec8ff): skip(a)

random.seed(11)
out = []
for case in range(400):
    col = Collection()
    col.time(F(random.uniform(0, 5)))
    a, b = random.uniform(-3.1, 3.1), random.uniform(-1.5, 1.5)
    fw = [F(math.cos(a) * math.cos(b)), F(math.sin(a) * math.cos(b)), F(-math.sin(b))]
    left = [F(-math.sin(a)), F(math.cos(a)), 0.0]
    up = [F(fw[1] * left[2] - fw[2] * left[1]), F(fw[2] * left[0] - fw[0] * left[2]), F(fw[0] * left[1] - fw[1] * left[0])]
    cpi = random.randrange(3)
    for c in range(3): col.cp(c, [F(random.uniform(-200, 200)) for _ in range(3)], fw, left, up)
    pt = [F(random.uniform(-100, 100)) for _ in range(3)]
    nrm = [F(random.uniform(-2, 2)) for _ in range(3)] if case % 9 else [0.0, 0.0, 0.0]
    old, gO, gN = random.random() < 0.5, random.random() < 0.5, random.random() < 0.5
    mx = F(random.choice([-1.0, 0.0, random.uniform(10, 300)]))
    u.mem_write(OP, bytes(0x500)); u.mem_write(OP, struct.pack("<Q", VT))
    put(OP + 0x1e0, pt + nrm); u.mem_write(OP + 0x1f8, struct.pack("<iBB", cpi, gO, gN)); u.mem_write(OP + 0x4f0, bytes([old]))
    put(MAXV, [mx])
    n = random.choice([1, 3, 4, 7, 16, 21])
    blocks = (n + 3) // 4
    xyz = [[F(random.uniform(-300, 300)) for _ in range(3)] for _ in range(4 * blocks)]
    rad = [F(random.choice([0.0, random.uniform(0, 20)])) for _ in range(4 * blocks)]
    sc = [F(random.choice([1.0, random.uniform(0, 3)])) for _ in range(4 * blocks)]
    put(SCALES, sc)
    ax = col.attr(0, 3, xyz); col.attr(3, 1, rad)
    u.mem_write(col.BASE + 0x74, struct.pack("<i", n))
    u.mem_write(CTX, struct.pack("<iiQQ", 0, blocks, 0, 0))
    r = call(0x1800ebae0, OP, col.BASE, CTX) & 0xff
    out.append({"cps": [get(col.CPS + 0xe0 * c, 0x3c // 4) for c in range(3)], "cp": cpi, "pt": pt, "nrm": nrm, "old": old,
                "gO": gO, "gN": gN, "max": mx, "xyz": xyz, "rad": rad, "sc": sc, "n": n,
                "out": col.read_attr(ax, 3, 4 * blocks), "ret": r})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(c["ret"] for c in out))

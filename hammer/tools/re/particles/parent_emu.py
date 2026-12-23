"""Run particles 20261124's C_OP_CollideWithParentParticles apply (vf 0x118 = 0x1800ea1a0) in unicorn on random child
and parent particle sets; writes the vectors for web/src/features/particle-sim/constraints-parent.test.ts.

    python parent_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

The float inputs are stubbed: m_flRadiusScale's block fill (FUN_1800e7250 at 0x1800ea21f, 4 floats a block) and
m_flParentRadiusScale's evaluation (FUN_18005b350 at 0x1800ea313 leaves a pointer to one float per parent particle,
stride 1). The one rsqrtps (0x1800ea810) runs natively.
"""
import json, random, struct, sys
from emu_base import F, Collection, HEAP, IMP, call, native_sse, put, u, SCR
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RIP, UC_X86_REG_RBP, UC_X86_REG_RAX

native_sse(0x1800ea810, 0x52, 0, 2)
OP, VT, CTX, SCALES, PSCALES = SCR + 0x1000, SCR + 0x3000, SCR, SCR + 0x4000, SCR + 0x6000
u.mem_write(VT + 0xd0, struct.pack("<Q", IMP + 0x800))
u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: uc.reg_write(UC_X86_REG_RAX, 0), begin=IMP + 0x800, end=IMP + 0x800)


def skip(addr, fn=None):
    def h(uc, a, s, d):
        if fn: fn(uc)
        uc.reg_write(UC_X86_REG_RIP, a + 5)
    u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)


def lanefill(uc):
    rc = uc.reg_read(UC_X86_REG_RCX)
    uc.mem_write(rc, struct.pack("<QI", SCALES, 1)); uc.mem_write(rc + 0x40, bytes(8))


skip(0x1800ea21f, lanefill)
skip(0x1800ea313, lambda uc: uc.mem_write(uc.reg_read(UC_X86_REG_RBP) + 0x20, struct.pack("<QI", PSCALES, 1)))
skip(0x1800ea947)


class Parent(Collection):
    BASE, CPS, MAP, ATTRS = HEAP + 0x80_0000, HEAP + 0x80_1000, HEAP + 0x80_0800, HEAP + 0x81_0000


random.seed(17)
out = []
for case in range(300):
    col = Collection(); par = Parent()
    u.mem_write(OP, bytes(0x500)); u.mem_write(OP, struct.pack("<Q", VT))
    n, m = random.choice([1, 3, 4, 8, 13]), random.choice([0, 1, 2, 5, 9])
    blocks, pb = (n + 3) // 4, (m + 3) // 4
    spread = random.choice([5, 30, 200])
    xyz = [[F(random.uniform(-spread, spread)) for _ in range(3)] for _ in range(4 * blocks)]
    pxyz = [[F(random.uniform(-spread, spread)) for _ in range(3)] for _ in range(4 * max(pb, 1))]
    if case % 6 == 0 and m: pxyz[0] = list(xyz[0])
    rad = [F(random.choice([0.0, random.uniform(0, 20)])) for _ in range(4 * blocks)]
    prad = [F(random.choice([0.0, random.uniform(0, 20)])) for _ in range(len(pxyz))]
    sc = [F(random.choice([1.0, random.uniform(0, 2)])) for _ in range(4 * blocks)]
    psc = [F(random.choice([1.0, random.uniform(0, 2)])) for _ in range(len(pxyz))]
    put(SCALES, sc); put(PSCALES, psc)
    ax = col.attr(0, 3, xyz); col.attr(3, 1, rad)
    par.attr(0, 3, pxyz); par.attr(3, 1, prad)
    u.mem_write(col.BASE + 0x74, struct.pack("<i", 4 * blocks)); u.mem_write(par.BASE + 0x74, struct.pack("<i", m))
    u.mem_write(col.BASE + 0x28, struct.pack("<Q", par.BASE if case % 25 else 0))
    u.mem_write(CTX, struct.pack("<iiQQ", 0, blocks, 0, 0))
    r = call(0x1800ea1a0, OP, col.BASE, CTX) & 0xff
    out.append({"parent": case % 25 != 0, "xyz": xyz, "rad": rad, "sc": sc, "pxyz": pxyz[:m], "prad": prad[:m], "psc": psc[:m],
                "out": col.read_attr(ax, 3, 4 * blocks), "ret": r})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(c["ret"] for c in out))

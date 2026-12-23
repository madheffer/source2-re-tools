"""Run particles 20261124's C_OP_BoxConstraint apply (vf 0x118 = 0x1800ee510, with FUN_180049850, the inverse
0x18035d150 and the block transform 0x18035e880) in unicorn on random boxes, CPs and particles over its six paths
(CP −1 / CP / CP local, with and without m_bAccountForRadius); the vector inputs are literals (type 0), so no
evaluator runs. Writes the vectors for web/src/features/particle-sim/constraints-box.test.ts.

    python box_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)
"""
import json, math, random, struct, sys
from emu_base import F, Collection, call, get, put, u, SCR

OP, CTX = SCR + 0x1000, SCR
random.seed(5)
out = []
for case in range(480):
    col = Collection()
    a, b, c = (random.uniform(-3.1, 3.1) for _ in range(3))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    R = [[ca * cb, ca * sb * sc - sa * cc, ca * sb * cc + sa * sc], [sa * cb, sa * sb * sc + ca * cc, sa * sb * cc - ca * sc], [-sb, cb * sc, cb * cc]]
    s = random.choice([1.0, 1.0, random.uniform(0.3, 2)])
    fw = [F(R[k][0] * s) for k in range(3)]; left = [F(R[k][1] * s) for k in range(3)]; up = [F(R[k][2] * s) for k in range(3)]
    for i in range(3): col.cp(i, [F(random.uniform(-200, 200)) for _ in range(3)], fw, left, up)
    cp = random.choice([-1, 0, 1, 2])
    local, rad = random.random() < 0.5, random.random() < 0.5
    lo = [F(random.uniform(-150, 0)) for _ in range(3)]
    hi = [F(random.uniform(0, 150)) for _ in range(3)]
    if case % 7 == 0: lo, hi = hi, lo
    u.mem_write(OP, bytes(0x1000))
    u.mem_write(OP + 0x1f0, struct.pack("<i", 0)); put(OP + 0x1f4, lo)
    u.mem_write(OP + 0x8c8, struct.pack("<i", 0)); put(OP + 0x8cc, hi)
    u.mem_write(OP + 0xf90, struct.pack("<iBB", cp, local, rad))
    n = random.choice([1, 3, 4, 7, 16, 21])
    blocks = (n + 3) // 4
    xyz = [[F(random.uniform(-400, 400)) for _ in range(3)] for _ in range(4 * blocks)]
    radii = [F(random.choice([0.0, random.uniform(0, 30)])) for _ in range(4 * blocks)]
    ax = col.attr(0, 3, xyz); col.attr(3, 1, radii)
    u.mem_write(col.BASE + 0x74, struct.pack("<i", n))
    u.mem_write(CTX, struct.pack("<iiQQ", 0, blocks, 0, 0))
    r = call(0x1800ee510, OP, col.BASE, CTX) & 0xff
    out.append({"cps": [get(col.CPS + 0xe0 * i, 0x3c // 4) for i in range(3)], "cp": cp, "local": local, "rad": rad,
                "lo": lo, "hi": hi, "xyz": xyz, "r": radii, "out": col.read_attr(ax, 3, 4 * blocks), "ret": r})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(c["ret"] for c in out))

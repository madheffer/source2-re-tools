"""Run particles 20261124's C_OP_ConstrainDistanceToPath apply (vf 0x118 = 0x1800eaba0) after its post-load
0x1800eab00 in unicorn on random paths and particles; writes the vectors for
web/src/features/particle-sim/constraints-path.test.ts.

    python dist_path_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

The path evaluation 0x18004d110 (ported and checked in paths.ts) is stubbed at its call (0x1800eace0): the start, mid
and end points it writes ([rsp+0x20] / [rsp+0x28] / [rsp+0x30]) are the case's. The one rsqrtps (0x1800eb090) runs
natively.
"""
import json, random, struct, sys
from emu_base import F, Collection, call, get, native_sse, put, u, SCR
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RIP

native_sse(0x1800eb090, 0x52, 0, 7)
OP, CTX = SCR + 0x1000, SCR
SME = [None]


def path_stub(uc, a, s, d):
    sp = uc.reg_read(UC_X86_REG_RSP)
    for k in range(3):
        ptr = struct.unpack("<Q", uc.mem_read(sp + 0x20 + 8 * k, 8))[0]
        uc.mem_write(ptr, struct.pack("<3f", *SME[0][k]))
    uc.reg_write(UC_X86_REG_RIP, a + 5)


u.hook_add(UC_HOOK_CODE, path_stub, begin=0x1800eace0, end=0x1800eace0)
random.seed(19)
out = []
for case in range(400):
    col = Collection()
    now = F(random.uniform(0, 30)); col.time(now)
    SME[0] = [[F(random.uniform(-300, 300)) for _ in range(3)] for _ in range(3)]
    mn = F(random.choice([0.0, random.uniform(0, 40)]))
    mx = [F(random.choice([-1.0, random.uniform(0, 200), 100.0])) for _ in range(3)]
    if case % 4 == 0: mx[1] = mx[2] = mx[0]
    travel = F(random.choice([10.0, random.uniform(0, 5), 0.0]))
    fs, ft = random.choice([19, 19, 5]), random.choice([19, 19, 6])
    u.mem_write(OP, bytes(0x400))
    put(OP + 0x1e0, [mn] + mx)
    u.mem_write(OP + 0x1f0, struct.pack("<iii", 0, -1, 0))
    put(OP + 0x230, [travel]); u.mem_write(OP + 0x234, struct.pack("<ii", fs, ft))
    call(0x1800eab00, OP)
    post = [struct.unpack("<f", u.mem_read(OP + 0x1e0 + 4 * k, 4))[0] for k in range(4)]
    n = random.choice([1, 3, 4, 7, 16])
    blocks = (n + 3) // 4
    spread = random.choice([20, 150, 500])
    xyz = [[F(random.uniform(-spread, spread)) for _ in range(3)] for _ in range(4 * blocks)]
    ct = [F(now - random.uniform(-1, 40)) for _ in range(4 * blocks)]
    sc = [F(random.uniform(0, 3)) for _ in range(4 * blocks)]
    mt = [F(random.uniform(-0.5, 1.5)) for _ in range(4 * blocks)]
    ax = col.attr(0, 3, xyz); col.attr(8, 1, ct); col.attr(5, 1, sc); col.attr(6, 1, mt)
    u.mem_write(col.BASE + 0x74, struct.pack("<i", 4 * blocks))
    u.mem_write(CTX, struct.pack("<iiQQ", 0, blocks, 0, 0))
    r = call(0x1800eaba0, OP, col.BASE, CTX) & 0xff
    out.append({"now": now, "sme": SME[0], "pre": [mn] + mx, "post": post, "travel": travel, "fs": fs, "ft": ft, "xyz": xyz,
                "ct": ct, "sc": sc, "mt": mt, "out": col.read_attr(ax, 3, 4 * blocks), "ret": r})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(c["ret"] for c in out))

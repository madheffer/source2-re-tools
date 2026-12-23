"""Run particles 20261124's C_OP_ConstrainDistanceToUserSpecifiedPath apply (vf 0x118 = 0x1800eb330, with the path
point helper FUN_1800a3540 and its rotate 0x18035eb90) in unicorn on random paths and particles; writes the vectors for
web/src/features/particle-sim/constraints-user-path.test.ts.

    python user_path_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

The import fmodf (IAT 0x180467808) runs as math.fmod (exact for floats); the one rsqrtps (0x1800eb7f2) runs natively.
"""
import json, random, struct, sys
from emu_base import F, Collection, call, fmodf, get, hook_import, native_sse, put, u, SCR

hook_import(0x180467808, fmodf)
native_sse(0x1800eb7f2, 0x52, 4, 4)
OP = SCR + 0x1000
PTS = SCR + 0x2000
random.seed(7)
out = []
for case in range(300):
    col = Collection()
    now = F(random.uniform(0, 20)); col.time(now)
    for c in range(4):
        ang = [random.uniform(-3.1, 3.1) for _ in range(3)]
        import math
        ca, sa, cb, sb = math.cos(ang[0]), math.sin(ang[0]), math.cos(ang[1]), math.sin(ang[1])
        fw = [F(ca * cb), F(sa * cb), F(-sb)]; left = [F(-sa), F(ca), 0.0]
        up = [F(fw[1] * left[2] - fw[2] * left[1]), F(fw[2] * left[0] - fw[0] * left[2]), F(fw[0] * left[1] - fw[1] * left[0])]
        col.cp(c, [F(random.uniform(-300, 300)) for _ in range(3)], fw, left, up)
    npts = random.choice([2, 3, 5, 8, 33, 40]) if case % 10 else 1
    pts = []
    for i in range(npts):
        pts.append({"cp": random.randrange(4), "local": random.random() < 0.5,
                    "off": [F(random.uniform(-100, 100)) for _ in range(3)],
                    "dur": F(random.choice([random.uniform(0.05, 3), 0.0, -0.5]) if random.random() < 0.1 else random.uniform(0.05, 3))})
    raw = b""
    for p in pts: raw += struct.pack("<iB3x3ff", p["cp"], 1 if p["local"] else 0, *p["off"], p["dur"])
    u.mem_write(PTS, raw)
    mn = F(random.choice([0.0, random.uniform(0, 30), 50.0]))
    mx = F(random.choice([random.uniform(0, 100), 5.0, 1e30]))
    scale = F(random.choice([1.0, random.uniform(0.1, 4), -1.0]))
    loop = random.random() < 0.5
    put(OP + 0x1e0, [mn, mx, scale]); u.mem_write(OP + 0x1ec, bytes([1 if loop else 0, 0, 0, 0]))
    u.mem_write(OP + 0x1f0, struct.pack("<i4xQ", npts, PTS))
    n = random.choice([1, 3, 4, 7, 16])
    xyz = [[F(random.uniform(-400, 400)) for _ in range(3)] for _ in range(n)]
    ct = [F(now - random.uniform(-1, 25)) for _ in range(n)]
    ax = col.attr(0, 3, xyz); col.attr(8, 1, ct, pad=float("nan"))  # lanes past n: a NaN age hits no segment, so they never move
    u.mem_write(SCR, struct.pack("<ii", 0, (n + 3) // 4))
    r = call(0x1800eb330, OP, col.BASE, SCR) & 0xff
    res = col.read_attr(ax, 3, n)
    out.append({"now": now, "cps": [get(col.CPS + 0xe0 * c, 0x3c // 4) for c in range(4)], "pts": pts, "min": mn, "max": mx,
                "scale": scale, "loop": loop, "xyz": xyz, "ct": ct, "out": res, "ret": r})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(c["ret"] for c in out))

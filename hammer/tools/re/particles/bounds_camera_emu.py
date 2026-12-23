"""Run particles 20261124's collection bounds FUN_18004a800 and the camera part of FUN_180042370 (with
TransformFromBasis 0x18035fb70, the decomposition 0x18035d4d0 and matrix -> quaternion 0x1803602a0) in unicorn.
Bounds: random particles (counts across the 4-lane blocks and the tail), radii, previous positions and trail lengths,
with and without a trail renderer's max length (def +0x3ac / +0x3b0), dt 0 and not, GPU flag (+0x84).
Camera: a fake scene system whose GetBounds (vf 0xf0) returns a random box, a view (+0x10 origin, +0x194 / +0x1a0 /
+0x1ac axes) from random rotations and scales, the root's +0x8c8 either -1 or a random earlier distance.
Writes the vectors for web/src/features/particle-sim/system-bounds.test.ts and camera-input.test.ts.

    python bounds_camera_emu.py <bounds.json> <camera.json>     (HAMMER_BINARIES = the folder of particles_20261124.dll)
"""
import json, math, random, struct, sys
from emu_base import F, U32, Collection, call, get, put, u, native_sse, SCR, HEAP
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9
from unicorn import UC_HOOK_CODE

native_sse(0x18004ada8, 0x53, 1, 7)
DEF, PDEF = SCR + 0x2000, SCR + 0x1000
FLT_MAX = 3.4028234663852886e38
random.seed(11)
bounds = []
for case in range(300):
    col = Collection()
    u.mem_write(DEF, bytes(0x400))
    u.mem_write(PDEF, struct.pack("<Q", DEF)); u.mem_write(col.BASE + 0x18, struct.pack("<Q", PDEF))
    bmin = [F(random.choice([-10.0, random.uniform(-40, 5)])) for _ in range(3)]
    bmax = [F(random.choice([10.0, random.uniform(-5, 40)])) for _ in range(3)]
    put(DEF + 0x264, bmin + bmax)
    trail = random.random() < 0.5
    maxlen = F(random.choice([2000.0, random.uniform(1, 300)])) if trail else 0.0
    perdt = random.random() < 0.6
    put(DEF + 0x3ac, [maxlen]); u.mem_write(DEF + 0x3b0, bytes([perdt]))
    gpu = random.random() < 0.05
    n = random.choice([0, 1, 2, 3, 4, 5, 7, 8, 9, 13, 16, 23, 40])
    dt = F(random.choice([0.0, 1 / 64, random.uniform(0.001, 0.1)]))
    u.mem_write(col.BASE + 0x74, struct.pack("<i", n)); put(col.BASE + 0x64, [dt])
    u.mem_write(col.BASE + 0x84, bytes([gpu])); u.mem_write(col.BASE + 0x8b0, struct.pack("<I", 0))
    u.mem_write(col.BASE + 0xaa4, struct.pack("<i", -1))
    put(col.BASE + 0x258, [FLT_MAX] * 3 + [-FLT_MAX] * 3)
    blocks = max(1, (n + 3) // 4) + 1
    xyz = [[F(random.uniform(-500, 500)) for _ in range(3)] for _ in range(4 * blocks)]
    prev = [[F(v + random.choice([0.0, random.uniform(-30, 30)])) for v in p] for p in xyz]
    rad = [F(random.choice([0.0, 5.0, random.uniform(0, 50)])) for _ in range(4 * blocks)]
    tl = [F(random.choice([0.1, random.uniform(0, 3)])) for _ in range(4 * blocks)]
    col.attr(0, 3, xyz); col.attr(2, 3, prev); col.attr(3, 1, rad); col.attr(10, 1, tl)
    call(0x18004a800, col.BASE)
    bounds.append({"n": n, "dt": U32(dt), "gpu": gpu, "maxLen": U32(maxlen), "perDt": perdt, "bmin": [U32(v) for v in bmin],
                   "bmax": [U32(v) for v in bmax], "xyz": [[U32(v) for v in p] for p in xyz[:n + 4]],
                   "prev": [[U32(v) for v in p] for p in prev[:n + 4]], "r": [U32(v) for v in rad[:n + 4]],
                   "tl": [U32(v) for v in tl[:n + 4]], "box": get(col.BASE + 0x210, 12), "center": get(col.BASE + 0x270, 3),
                   "valid": (u.mem_read(col.BASE + 0x8c2, 1)[0] >> 3) & 1})

# camera: DAT_180655bf0 -> a fake scene system; vf 0xf0 (obj, min*, max*) writes the case's box
SS, VT, VIEW, P2 = SCR + 0x3000, SCR + 0x3100, SCR + 0x4000, SCR + 0x5000
GETB = 0x6300_0f00
u.mem_write(GETB, b"\xc3")
u.mem_write(0x180655bf0, struct.pack("<Q", SS)); u.mem_write(SS, struct.pack("<Q", VT)); u.mem_write(VT + 0xf0, struct.pack("<Q", GETB))
box = {}
u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: (put(uc.reg_read(UC_X86_REG_R8), box["min"]), put(uc.reg_read(UC_X86_REG_R9), box["max"])), begin=GETB, end=GETB)
camera = []
for case in range(300):
    col = Collection()
    a, b, c = (random.uniform(-3.1, 3.1) for _ in range(3))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    R = [[ca * cb, ca * sb * sc - sa * cc, ca * sb * cc + sa * sc], [sa * cb, sa * sb * sc + ca * cc, sa * sb * cc - ca * sc], [-sb, cb * sc, cb * cc]]
    s = [random.choice([1.0, 1.0, random.uniform(0.5, 2)]) for _ in range(3)]
    axes = [[F(R[k][i] * s[i]) for k in range(3)] for i in range(3)]
    org = [F(random.uniform(-3000, 3000)) for _ in range(3)]
    kind = random.random()
    if kind < 0.2: mn, mx = [-FLT_MAX] * 3, [FLT_MAX] * 3
    elif kind < 0.3: mn, mx = [FLT_MAX] * 3, [FLT_MAX] * 3
    else:
        mn = [F(math.floor(random.uniform(-2000, 2000))) for _ in range(3)]; mx = [F(v + math.ceil(random.uniform(1, 1500))) for v in mn]
    box["min"], box["max"] = mn, mx
    prior = random.choice([-1.0, F(random.uniform(0, 4000)), 0.0])
    u.mem_write(col.BASE + 0x28, struct.pack("<Q", 0)); u.mem_write(col.BASE + 0x8c2, bytes([2]))
    u.mem_write(col.BASE + 0x1e0, struct.pack("<Q", 0x1234)); u.mem_write(col.BASE + 0x74, struct.pack("<i", 0))
    put(col.BASE + 0x8c8, [prior]); put(col.BASE + 0x8d0, [0, 0, 0, 1, 0, 0, 0, 1])
    u.mem_write(VIEW, bytes(0x200)); put(VIEW + 0x10, org); put(VIEW + 0x194, axes[0]); put(VIEW + 0x1a0, axes[1]); put(VIEW + 0x1ac, axes[2])
    u.mem_write(P2, struct.pack("<QQ", 0, VIEW))
    call(0x180042370, col.BASE, P2)
    camera.append({"min": [U32(v) for v in mn], "max": [U32(v) for v in mx], "org": [U32(v) for v in org],
                   "axes": [[U32(v) for v in ax] for ax in axes], "prior": U32(prior), "out": get(col.BASE + 0x8c8, 1) + get(col.BASE + 0x8d0, 8)})
json.dump(bounds, open(sys.argv[1], "w")); json.dump(camera, open(sys.argv[2], "w"))
print(len(bounds), sum(c["valid"] for c in bounds), len(camera))

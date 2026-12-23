"""Run the rest of particles 20261124's ported initializers through their own vf 0x120 (0x1800a0e60: pieces, then vf 0x110
/ 0x118) in unicorn, and the cases init_emu.py and shape_emu.py leave out: a cleared attribute mask, transforms of a
control point range, speeds, exponents, scalar fields read and written as vectors. Writes the inputs and the result bits
for initializers-dll.test.ts.

    python attr_emu.py <out.json> [rounds] [seed] [class,class..]   (HAMMER_BINARIES = the folder holding particles / tier0 20261124)

- the post-load (vf 0x30) and the context init (vf 0x58) of a class that has one run first, on the case's own stream;
- a class that keeps something from emission to emission runs `runs` times on the same particles;
- V_powf, V_fmodf and V_sincosf run natively out of tier0; the collection's query answers one colour.
"""
from shape_emu import *
import shape_emu as H
from shape_emu import _t0

Q, PARENT, LIST, CONVAR = SCR + 0x500, HEAP + 0x80_0000, SCR + 0x700, SCR + 0x900
VTS = dict(RandomLifeTime=0x1804f3328, RandomRadius=0x1804fa3e8, RandomColor=0x1804eac28, InitFloat=0x1804fb548, RandomVector=0x1804f70a0, RingWave=0x1804f84d8,
           RandomSequence=0x1804f3a48, RandomYawFlip=0x1804f4d18, InheritFromParentParticles=0x1804ebd98, VelocityRandom=VT["VelocityRandom"],
           PositionOffset=VT["PositionOffset"], InitVec=VT["InitVec"], CreateWithinSphereTransform=SPHERE, CreateWithinBox=BOX)
_t0.V_fmodf.restype, _t0.V_fmodf.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
_t0.V_sincosf.restype, _t0.V_sincosf.argtypes = None, [ctypes.c_float, ctypes.c_void_p, ctypes.c_void_p]


def sincosf(uc):
    s, c = ctypes.c_float(), ctypes.c_float()
    _t0.V_sincosf(xmm_f(0), ctypes.addressof(s), ctypes.addressof(c))
    put(uc.reg_read(UC_X86_REG_RDX), [s.value]); put(uc.reg_read(UC_X86_REG_R8), [c.value])


hook_import(0x180467808, lambda uc: set_xmm_f(0, _t0.V_fmodf(xmm_f(0), xmm_f(1))))
hook_import(0x1804674c8, sincosf)
light = [0]
u64(Q, Q + 0x10); hook_import(Q + 0x10 + 0x18, lambda uc: uc.mem_write(uc.reg_read(UC_X86_REG_R8), bytes(light[0]) + b"\xff"))
u64(0x18065bad0, CONVAR); byte(CONVAR + 0x58, 1)
VECTORS = (0, 2, 6, 21, 41)
unit = lambda: F(R.uniform(0, 1))
rgb = lambda: [R.randint(0, 255) for _ in range(3)]
some = lambda n, g: [g() for _ in range(n)]


def floats(at):
    f = float_input(at); i32(at + 0x88, 16)
    return f


def vec(at, *a, **k):
    v = vec_input(at, *a, **k)
    for o in (0xa8, 0x220, 0x398, 0x510): i32(at + o + 0x88, 16)
    return v


def xform(x, types=(2, 2, 0, 3, 3)):
    f = dict(type=R.choice(types), turn=R.random() < 0.8, cp=R.randint(0, 3), max=R.randint(0, 3), grow=F(R.choice([0, 0, 2, 4])))
    i32(x + 0x10, f["type"]); byte(x + 0x5a, f["turn"]); i32(x + 0x5c, f["cp"], f["max"]); put(x + 0x64, [f["grow"]])
    return f


def ranged(cls):
    k = dict(lo=[F(R.uniform(0, 3))], hi=[F(R.uniform(0, 9))], exp=R.choice([1.0, 1.0, 2.0, 0.5, F(1.3), 3.25, 0.0, -0.5, 25.0]), simd=R.random() < 0.8)
    byte(CONVAR + 0x58, k["simd"])
    put(OBJ + 0x1e8, k["lo"] + k["hi"] + [k["exp"]])
    return k, [1 if cls == "RandomLifeTime" else 3]


def colour(c, out):
    k = dict(cmin=rgb(), cmax=rgb(), tmin=R.choice([[0] * 3, rgb()]), tmax=R.choice([[255] * 3, rgb()]), perc=R.choice([0.0, 0.0, unit(), 1.0, F(1.7)]), far=R.choice([32.0, 0.0, 9999.0]), tcp=R.randint(0, 3),
             out=out, mode=R.randint(0, 4), amp=F(R.uniform(0, 2)), light=R.choice([[0] * 3, [255] * 3, rgb()]), up=R.choice([None, None, [R.randint(0, 3), *rgb()]]), runs=R.choice([1, 2]))
    for o, v in ((0x204, k["cmin"]), (0x208, k["cmax"]), (0x20c, k["tmin"]), (0x210, k["tmax"])): u.mem_write(OBJ + o, bytes(v + [255]))
    put(OBJ + 0x214, [k["perc"], k["far"]]); i32(OBJ + 0x21c, k["tcp"], out, k["mode"]); put(OBJ + 0x228, [k["amp"]]); light[0] = k["light"]
    u64(c.BASE + 0x1d8, Q); i32(c.BASE + 0xc0, -1, -1); u64(c.BASE + 0x28, 0)
    if k["up"]: u64(c.BASE + 0x28, PARENT); i32(PARENT + 0xc0, k["up"][0]); u.mem_write(PARENT + 0xc4, bytes(k["up"][1:] + [255]))
    return k, [out]


def init_float(out):
    k = dict(value=floats(OBJ + 0x1e8), strength=floats(OBJ + 0x368), out=out, method=R.randint(0, 5))
    if R.random() < 0.5:
        k["strength"] = dict(k["strength"], type=0, literal=1.0); i32(OBJ + 0x378, 0); put(OBJ + 0x380, [1.0])
    i32(OBJ + 0x360, out, k["method"])
    return k, [out]


def vector(out):
    k = dict(vmin=r3(9), vmax=r3(9), out=out, evenly=R.random() < 0.5, seed=R.choice([-1, -1, 5, 700]))
    put(OBJ + 0x1e8, k["vmin"] + k["vmax"]); i32(OBJ + 0x200, out); byte(OBJ + 0x204, k["evenly"]); i32(OBJ + 0x208, k["seed"])
    return k, [out]


def ring():
    k = dict(xf=xform(OBJ + 0x1e8), floats=[floats(OBJ + o) for o in (0x250, 0x3c8, 0x540, 0x6b8, 0x830, 0x9a8, 0xb20, 0xc98)], evenly=R.random() < 0.6, flat=R.random() < 0.5, runs=R.choice([1, 2]))
    if R.random() < 0.6:
        v = R.choice([-1.0, 12.0, 0.0, 7.5]); k["floats"][0] = dict(k["floats"][0], type=0, literal=v); i32(OBJ + 0x260, 0); put(OBJ + 0x268, [v])
    byte(OBJ + 0xe10, k["evenly"]); byte(OBJ + 0xe11, k["flat"])
    return k, [0, 2]


def sequence():
    lo = R.randint(0, 5)
    k = dict(lo=lo, hi=lo + R.randint(0, 9), shuffle=R.random() < 0.5, linear=R.random() < 0.4, list=some(R.randint(1, 5), lambda: [R.randint(0, 9), R.choice([0.0, 1.0, 2.0, F(R.uniform(0, 4))])]) if R.random() < 0.4 else [], runs=2)
    i32(OBJ + 0x1e8, k["lo"], k["hi"]); byte(OBJ + 0x1f0, k["shuffle"]); byte(OBJ + 0x1f1, k["linear"]); i32(OBJ + 0x1f8, len(k["list"])); u64(OBJ + 0x200, LIST)
    u.mem_write(LIST, b"".join(struct.pack("<if", *e) for e in k["list"]))
    return k, [9]


def global_scale():
    k = dict(scale=F(R.uniform(0, 3)), by=R.choice([-1, -1, 0, 1, 2, 3]), cp=R.randint(0, 3), radius=R.random() < 0.7, place=R.random() < 0.6, speed=R.random() < 0.6)
    put(OBJ + 0x1e8, [k["scale"]]); i32(OBJ + 0x1ec, k["by"], k["cp"])
    for o, n in enumerate(("radius", "place", "speed")): byte(OBJ + 0x1f4 + o, k[n])
    return k, [0, 2, 3]


def inherit(c, out):
    dim, count = 3 if out in VECTORS else 1, R.choice([0, 1, 5, 9])
    vals = [some(3, lambda: F(R.uniform(-1, 2))) if dim == 3 else (R.randint(0, 999) if out == 14 else F(R.uniform(-1, 2))) for _ in range(12)]; ids = some(12, lambda: R.randint(0, 4095))
    k = dict(scale=F(R.uniform(-1, 3)), out=out, step=R.choice([1, 1, 2, 5]), random=R.random() < 0.4, rseed=R.choice([0, 0, 77]), version=R.choice([8, 14]), count=count, vals=vals, ids=ids, runs=2)
    put(OBJ + 0x1e8, [k["scale"]]); i32(OBJ + 0x1ec, out, k["step"]); byte(OBJ + 0x1f4, k["random"]); i32(OBJ + 0x1f8, k["rseed"]); i32(DEF + 8, k["version"])
    u64(c.BASE + 0x28, PARENT); i32(PARENT + 0x74, count); at = PARENT + 0x1000
    for a, d, v in ((out, dim, vals), (11, 1, ids)):
        u64(PARENT + 0x2d8 + 8 * a, at); byte(PARENT + 0x460 + a, 4 * d)
        for p, x in enumerate(v):
            for j, y in enumerate(x if d == 3 else [x]): (i32 if a in (11, 14) else lambda q, z: put(q, [z]))(at + 4 * ((p // 4) * 4 * d + j * 4 + p % 4), y)
        at += 0x1000
    return k, [out, 33, 46]


def init_vec():
    k = dict(input=vec(OBJ + 0x1e8), out=R.choice([0, 3, 3, 21]), method=R.randint(0, 5), unit=R.random() < 0.5, prev=R.random() < 0.5)
    if R.random() < 0.5: k["input"].update(type=3, attr=3); i32(OBJ + 0x1f8, 3); i32(OBJ + 0x254, 3)
    i32(OBJ + 0x8c0, k["out"], k["method"]); byte(OBJ + 0x8c8, k["unit"]); byte(OBJ + 0x8c9, k["prev"])
    return k, sorted({k["out"], 2})


def offset():
    k = dict(lo=vec(OBJ + 0x1e8), hi=vec(OBJ + 0x8c0), local=True, scaled=R.random() < 0.5, evenly=R.random() < 0.4, seed=R.choice([-1, 5]), xf=xform(OBJ + 0xf98, (0, 3, 3, 3)))
    byte(OBJ + 0x1000, k["local"]); byte(OBJ + 0x1001, k["scaled"]); byte(OBJ + 0x1004, k["evenly"]); i32(OBJ + 0x1008, k["seed"])
    return k, [0, 2]


def velocity():
    k = dict(lo=vec(OBJ + LO, R.random() < 0.5), hi=vec(OBJ + HI, R.random() < 0.5), floats=[floats(OBJ + 0x1f0), floats(OBJ + 0x368)], ignore=R.random() < 0.5, evenly=R.random() < 0.4, seed=R.choice([-1, 5]), cp=R.randint(0, 3))
    i32(OBJ + 0x1e8, k["cp"]); byte(OBJ + 0x1290, k["ignore"]); byte(OBJ + 0x1294, k["evenly"]); i32(OBJ + 0x1298, k["seed"])
    return k, [2]


def one(cls):
    u.mem_write(Collection.ATTRS, bytes(0x2_0000))  # what a read past an array's end finds
    c, at, w = world(); B, cur, last = c.BASE, w["cur"], w["first"] + w["n"]
    for a, make in ((1, unit), (4, unit), (6, lambda: r3(1)), (7, unit), (9, lambda: 1.0), (12, lambda: F(R.uniform(-9, 9))), (13, lambda: 1.0), (41, lambda: r3(9))):
        cur[a] = some(last, make); at[a] = c.attr(a, 3 if a in VECTORS else 1, cur[a])
    for a in (14, 33, 46): cur[a] = [7] * last; at[a] = c.attr(a, 1, cur[a]); i32(at[a], *cur[a])
    u.mem_write(OBJ, bytes(0x2000)); u64(OBJ, VTS[cls]); byte(OBJ + 0x1b8, 1); seed_thread(); H.heap[0] = HEAP + 0x60_0000
    w["values"] = R.choice([0, 0, 2, 5]); u64(B + 0x150, w["values"]); mask = (1 << 49) - 1
    if cls in ("RandomLifeTime", "RandomRadius"): k, outs = ranged(cls)
    elif cls == "RandomColor": k, outs = colour(c, R.choice([6, 6, 6, 21, 3]))
    elif cls == "InitFloat": k, outs = init_float(R.choice([1, 7, 4, 12, 3, 6]))
    elif cls == "RandomVector": k, outs = vector(R.choice([21, 21, 0, 3]))
    elif cls == "RingWave": k, outs = ring()
    elif cls == "RandomSequence": k, outs = sequence()
    elif cls == "RandomSecondSequence": k, outs = dict(lo=R.randint(0, 3), hi=R.randint(3, 9)), [13]; i32(OBJ + 0x1e8, k["lo"], k["hi"])
    elif cls == "RandomYawFlip": k, outs = dict(percent=unit()), [12]; put(OBJ + 0x1e8, [k["percent"]])
    elif cls == "GlobalScale": k, outs = global_scale()
    elif cls == "InheritFromParentParticles": k, outs = inherit(c, R.choice([0, 3, 4, 6, 7, 14, 21, 41]))
    elif cls == "InitFloatCollection": k, outs = dict(value=floats(OBJ + 0x1e8), out=R.choice([3, 7, 14, 21])), None; outs = [k["out"]]; i32(OBJ + 0x360, k["out"])
    elif cls == "InitVec": k, outs = init_vec()
    elif cls == "PositionOffset": k, outs = offset()
    elif cls == "VelocityRandom": k, outs = velocity()
    else: k, _, mask = (sphere if cls == "CreateWithinSphereTransform" else box)(c, at, w); outs = [0, 2, 21]
    if cls in ("CreateWithinSphereTransform", "CreateWithinBox") or (cls == "RingWave" and R.random() < 0.5): mask &= ~(1 << k.get("vel", 2)) & ~4
    slots = struct.unpack("<12Q", u.mem_read(VTS[cls], 96)); k["runs"] = k.get("runs", 1)
    if slots[6] != 0x180018100: call(slots[6], OBJ, DEF)  # the post-load; 0x180018100 is an empty one
    if slots[11] != 0x180018100: call(slots[11], OBJ, B, SEED)
    for _ in range(k["runs"]):
        i32(B + 0x94, 0)  # 0x18001a850 puts +0x90 back there before each initializer
        call(0x1800a0e60, OBJ, B, w["first"], w["n"], (mask, SEED))
    k.update(w, cls=cls, mask=mask, outs=outs, res=[c.read_attr(at[a], 3 if a in VECTORS else 1, last)[w["first"]:] for a in outs],
             drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"])
    k["cur"] = {a: v for a, v in cur.items() if a in (0, 2, 3, 8, 11, 21) or a in outs}
    return k


def vtable_of(name):
    """A class' vtable by its RTTI name, for the classes without a block path."""
    s = img.find(b".?AV" + name.encode() + b"@@\0"); td = s - 16
    col = img.find(struct.pack("<I", td))
    while col >= 0:
        q = img.find(struct.pack("<Q", PB + col - 12))
        if struct.unpack("<I", img[col - 12:col - 8])[0] == 1 and q >= 0: return PB + q + 8
        col = img.find(struct.pack("<I", td), col + 1)


for n in ("RandomSecondSequence", "GlobalScale", "InitFloatCollection"): VTS[n] = vtable_of("C_INIT_" + n)

if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3]) if len(a) > 3 else 20261225); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 12):
        for cls in (a[4].split(",") if len(a) > 4 else VTS):
            try: out.append(one(cls))
            except Exception as e: s = f"{cls} {e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", err or "")

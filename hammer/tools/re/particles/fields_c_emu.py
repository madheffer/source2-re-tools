"""fields_emu.py for the ground, the grid, a flight between points, the parent's event particles and the transform remaps."""
from fields_emu import *
from shape_emu import _t0

GRP, KILLED = HEAP + 0x90_0000, HEAP + 0x90_1000
call(0x1800b1fa0)  # the attributes' types (0x18065a520)
u64(0x180655c60, GRP); u64(GRP, GRP + 0x10); u64(GRP + 0x10 + 0x120, 0x1800b2400)
i32(0x180693a84, -0x8000_0000); i32(0x18070edb0, 1)  # gameinfo.gi Particles/ParticleTraceOffsetOnlyHit as CS2 has it
hook_import(Q + 0x10 + 0xa0, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0))  # what m_nIgnoreCP's object leaves out

for slot, name in ((0x1804677d8, "V_sinf"), (0x1804677c8, "V_cosf")):
    fn = getattr(_t0, name); fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]
    hook_import(slot, lambda uc, fn=fn: set_xmm_f(0, fn(xmm_f(0))))


@case("PositionPlaceOnGround", 0x18013b360)
def place_on_ground(c, at, w):
    f = dict(m_flOffset=fin(0x1e8), m_flMaxTraceLength=fin(0x360), m_vecTraceDir=vin(0x4d8), m_nTraceSet=whole(0xc30, R.randint(0, 3)), m_nTraceMissBehavior=whole(0xc40, R.randint(0, 2)),
             m_bIncludeWater=flag(0xc44), m_nAttribute=whole(0xc48, R.choice([0, 0, 0, 21, 15])), m_bSetPXYZOnly=flag(0xc4c, 0.2), m_bSetNormal=flag(0xc4d), m_nGroundNormalAttribute=whole(0xc50, R.choice([21, 21, 15])),
             m_bOffsetonColOnly=flag(0xc54), m_flOffsetByRadiusFactor=fl(0xc58, R.choice([0.0, 1.0, uni(-1, 2)])), m_nPreserveOffsetCP=whole(0xc5c, R.choice([-1, -1, 0, 2])), m_nIgnoreCP=whole(0xc60, -1))
    if R.random() < 0.5: f["m_vecTraceDir"] = down(0x4d8)
    return f, [0, 1, 2, 15, 21]


def down(o):
    v = vec(OBJ + o); v.update(type=0, literal=[0.0, 0.0, -1.0]); i32(OBJ + o + 0x10, 0); put(OBJ + o + LIT, v["literal"])
    return v


LIT = 0x14


@case("CreateOnGrid", runs=(1, 2))
def grid(c, at, w):
    n = lambda o: fix(o, R.choice([0.0, 1.0, 2.0, 3.0, 4.0, 2.5])) if R.random() < 0.85 else fin(o)
    return dict(m_nXCount=n(0x1e8), m_nYCount=n(0x360), m_nZCount=n(0x4d8), m_nXSpacing=fin(0x650), m_nYSpacing=fin(0x7c8), m_nZSpacing=fin(0x940),
                m_nControlPointNumber=whole(0xab8, R.randint(-1, 3)), m_bLocalSpace=flag(0xabc), m_bCenter=flag(0xabd), m_bHollow=flag(0xabe)), [0, 2]


@case("MoveBetweenPoints")
def between(c, at, w):
    z = lambda o, p: fix(o, 0.0) if R.random() < p else fin(o)
    return dict(m_flSpeedMin=fin(0x1e8), m_flSpeedMax=fin(0x360), m_flEndSpread=z(0x4d8, 0.4), m_flStartOffset=z(0x650, 0.4), m_flEndOffset=z(0x7c8, 0.4),
                m_nEndControlPointNumber=whole(0x940, R.randint(0, 3)), m_bTrailBias=flag(0x944)), [0, 1, 2], dict(reads=[10])


@case("InitFromParentKilled")
def parent_killed(c, at, w):
    a = R.choice([-1, 0, 3, 6, 11, 14, 21, 33, 45, 47, 7]); vec3 = a in VECS; g = (lambda: r3(50)) if vec3 else (lambda: R.randint(0, 4000)) if a in INTS else (lambda: uni(-5, 9))
    vals, ids, on = some(12, g), some(R.choice([0, 1, 4, 30]), lambda: R.randint(0, 11)), R.random() < 0.85
    if on: u64(c.BASE + 0x28, PARENT); i32(PARENT + 0x74, 12)
    u64(c.BASE + 0x98, KILLED if ids else 0); i32(c.BASE + 0xa0, len(ids)); i32(KILLED, *ids) if ids else None
    if a >= 0:
        d = 3 if vec3 else 1; u64(PARENT + 0x2d8 + 8 * a, PARENT + 0x1000); byte(PARENT + 0x460 + a, 4 * d)
        for p, x in enumerate(vals):
            for j, y in enumerate(x if vec3 else [x]): (i32 if a in INTS else lambda q, v: put(q, [v]))(PARENT + 0x1000 + 4 * ((p // 4) * 4 * d + j * 4 + p % 4), y)
    mask = (1 << 49) - 1 - ((1 << a) if a >= 0 and R.random() < 0.1 else 0)
    return dict(m_nAttributeToCopy=whole(0x1e8, a), m_nEventType=whole(0x1ec, 1)), [max(a, 0)], dict(mask=mask, killed=ids, parentCount=12 if on else None, parentVals={max(a, 0): vals})


@case("RemapInitialDirectionToTransformToVector", 0x180161090)
def direction(c, at, w):
    return dict(m_TransformInput=xf(0x1e8), m_nFieldOutput=whole(0x250, R.choice([21, 21, 15, 2, 0])), m_flScale=fl(0x254, uni(-2, 3)), m_flOffsetRot=fl(0x258, R.choice([0.0, uni(-180, 180)])),
                m_vecOffsetAxis=triple(0x25c, R.choice([[0.0] * 3, [0.0, 0.0, 1.0], r3(1)])), m_bNormalize=flag(0x268)), [struct.unpack("<i", u.mem_read(OBJ + 0x250, 4))[0]], dict(all=1)


@case("RemapTransformToVector")
def transform_to_vector(c, at, w):
    lo, hi = r3(200), r3(200)
    if R.random() < 0.3: hi[R.randint(0, 2)] = lo[0]; hi[0] = lo[0]
    out = R.choice([0, 0, 21, 2, 6, 15])
    return dict(m_nFieldOutput=whole(0x1e8, out), m_vInputMin=triple(0x1ec, lo), m_vInputMax=triple(0x1f8, hi), m_vOutputMin=triple(0x204, r3(20)), m_vOutputMax=triple(0x210, r3(20)),
                m_TransformInput=xf(0x220), m_LocalSpaceTransform=xf(0x288, (0, 0, 2, 2, 3)), m_flStartTime=fl(0x2f0, R.choice([-1.0, uni(0, 2)])), m_flEndTime=fl(0x2f4, R.choice([-1.0, uni(1, 6), uni(1, 6)])),
                m_nSetMethod=whole(0x2f8, R.randint(0, 5)), m_bOffset=flag(0x2fc), m_bAccelerate=flag(0x2fd), m_flRemapBias=fl(0x300, R.choice([0.5, 0.5, uni(0, 1)]))), [out, 2]


@case("InitVecCollection")
def vec_collection(c, at, w): return dict(m_InputValue=vin(0x1e8), m_nOutputField=whole(0x8c0, R.choice([0, 6, 21, 15]))), [struct.unpack("<i", u.mem_read(OBJ + 0x8c0, 4))[0]]


if __name__ == "__main__":
    if sys.argv[1] == "types": print(struct.unpack("<49i", u.mem_read(0x18065a520, 196)))
    else: main()

"""fields_emu.py for the initializers that take the sheet, the parent, a control point's motion or orientation, or a path."""
from fields_emu import *
from shape_emu import _t0

_t0.V_atan2f.restype, _t0.V_atan2f.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
hook_import(0x1804674e0, lambda uc: set_xmm_f(0, _t0.V_atan2f(xmm_f(0), xmm_f(1))))
MORE = HEAP + 0x90_0000
hook_import(MORE + 0x510, lambda uc: uc.reg_write(UC_X86_REG_RAX, MORE + 0x1000))
hook_import(MORE + 0x310, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0))


@case("SequenceLifeTime")
def sequence_life(c, at, w):
    """Renderers that name a sheet or none (vf 0x110): its remap (+8, a count at +0) and records (0x20 each)."""
    kind = R.choice([0, 1, 2, 2, 2, 3]); times = [F(R.choice([0.0, uni(0.1, 9), uni(0.1, 9)])) for _ in range(4)]; remap = [R.randint(-1, 3) for _ in range(R.randint(1, 9))]
    for i in (0, 1): u64(MORE + 0x100 * i, MORE + 0x200 + 0x200 * i)  # the renderers: their vf 0x110 above
    rows = [[], [0], [0, 1], [None, 1]][kind]
    i32(DEF + 0xa0, len(rows)); u64(DEF + 0xa8, MORE + 0x700); [u64(MORE + 0x700 + 8 * j, 0 if r is None else MORE + 0x100 * r) for j, r in enumerate(rows)]
    i32(MORE + 0x1000, len(remap)); u64(MORE + 0x1008, MORE + 0x1100); i32(MORE + 0x1100, *remap); sheet_records(times)
    return dict(m_flFramerate=fl(0x1e8, R.choice([30.0, uni(1, 60), 0.0]))), [1], dict(reads=[9], sheet=dict(remap=remap, times=times) if 1 in rows else None, seq=set_ints(c, at, w, 9, lambda: R.choice([-1, 0, 1, 2, 3, 5, 8, 12])))


def set_ints(c, at, w, a, g):
    w["cur"][a] = [float(g()) for _ in w["cur"][a]]; at[a] = c.attr(a, 1, w["cur"][a])
    return 0


def sheet_records(times):
    i32(MORE + 0x1038, 0x1200 - 0x1038)  # the block's own offset to its records
    for i, t in enumerate(times): put(MORE + 0x1200 + 0x20 * i + 0x10, [t])


@case("CreateFromParentParticles", runs=(1, 2, 3))
def from_parent(c, at, w):
    count = R.choice([0, 1, 5, 9, 12, 12, None]); vals = {a: some(12, lambda: r3(50)) for a in (0, 2)}; vals[11] = some(12, lambda: R.randint(0, 4095))
    if count is not None:
        u64(c.BASE + 0x28, PARENT); i32(PARENT + 0x74, count); p0 = PARENT + 0x1000
        for a, v in vals.items():
            d = 3 if a != 11 else 1; u64(PARENT + 0x2d8 + 8 * a, p0); byte(PARENT + 0x460 + a, 4 * d)
            for p, x in enumerate(v):
                for j, y in enumerate(x if d == 3 else [x]): (i32 if a == 11 else lambda q, z: put(q, [z]))(p0 + 4 * ((p // 4) * 4 * d + j * 4 + p % 4), y)
            p0 += 0x1000
    ver = R.choice([8, 14, 14]); i32(DEF + 8, ver)
    return dict(m_flVelocityScale=fl(0x1e8, R.choice([0.0, 1.0, uni(-1, 2)])), m_flIncrement=fl(0x1ec, R.choice([1.0, 1.0, 2.0, 0.5, uni(0.1, 3)])), m_bRandomDistribution=flag(0x1f0, 0.4),
                m_nRandomSeed=whole(0x1f4, R.choice([0, 0, 77])), m_bSubFrame=flag(0x1f8), m_bSetRopeSegmentID=flag(0x1f9)), [0, 1, 2, 33, 46, 47], \
        dict(version=ver, parentCount=count, parentVals=vals)


@case("NormalAlignToCP")
def normal_align(c, at, w): return dict(m_transformInput=xf(0x1e8), m_nControlPointAxis=whole(0x250, R.randint(0, 5))), [21]


@case("NormalOffset")
def normal_offset(c, at, w):
    small = R.random() < 0.3
    f = dict(m_OffsetMin=triple(0x1e8, [0.0] * 3 if small else r3(3)), m_OffsetMax=triple(0x1f4, [0.0] * 3 if small else r3(3)), m_nControlPointNumber=whole(0x200, R.choice([-1, 0, 1, 2, 3])), m_bLocalCoords=flag(0x204), m_bNormalize=flag(0x205, 0.7))
    if small and R.random() < 0.7:
        k = R.choice([0.0, 1e-12, 1e-20, 1e19]); w["cur"][21] = [[F(x * k) for x in v] for v in w["cur"][21]]; at[21] = c.attr(21, 3, w["cur"][21])
    return f, [21]


@case("Orient2DRelToCP", 0x180143290)
def orient_2d(c, at, w):
    out = R.choice([4, 4, 12, 3]); cp = R.randint(0, 3)
    if R.random() < 0.2: w["cur"][0][w["first"]] = list(w["cps"][cp][0]); at[0] = c.attr(0, 3, w["cur"][0])
    return dict(m_nCP=whole(0x1e8, cp), m_nFieldOutput=whole(0x1ec, out), m_flRotOffset=fl(0x1f0, R.choice([0.0, uni(-360, 360)]))), [out]


@case("InheritVelocity")
def inherit_velocity(c, at, w):
    far = R.choice([0.01, 3, 60])
    before = [[F(x + R.uniform(-far, far)) for x in k[0]] for k in w["cps"]]
    for i, p in enumerate(before): put(c.CPS + 0xe0 * i + 0xc, p)
    if R.random() < 0.15: w["dt"] = 0.0; put(c.BASE + 0x64, [0.0])
    return dict(m_nControlPointNumber=whole(0x1e8, R.choice([-2, 0, 1, 2, 3])), m_flVelocityScale=fl(0x1ec, uni(-2, 3))), [2], dict(before=before)


@case("RemapTransformOrientationToRotations", 0x18035d720)
def orientation(c, at, w):
    f = dict(m_TransformInput=xf(0x1e8), m_vecRotation=triple(0x250, R.choice([[0.0] * 3, r3(180)])), m_bUseQuat=flag(0x25c), m_bWriteNormal=flag(0x25d))
    if R.random() < 0.2:  # straight up or down: the pitch of 90 degrees both ways out of the matrix
        i = f["m_TransformInput"]["cp"]; s = R.choice([1.0, -1.0]); axes = [[0.0, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, 0.0]]
        w["cps"][i][1:4] = axes; c.cp(i, w["cps"][i][0], *axes)
    return f, [4, 12, 20, 21]


@case("ScaleVelocity")
def scale_velocity(c, at, w): return dict(m_vecScale=vin(0x1e8)), [2]


@case("CreateAlongPath")
def along_path(c, at, w):
    P0 = 0x4e0
    path = dict(m_nStartControlPointNumber=whole(P0, R.choice([-1, 0, 0, 1])), m_nMidControlPointNumber=whole(P0 + 4, R.choice([-1, -1, 2])), m_nEndControlPointNumber=whole(P0 + 8, R.randint(0, 3)),
                m_nBulgeControl=whole(P0 + 0xc, R.randint(0, 2)), m_flBulge=fl(P0 + 0x10, R.choice([0.0, uni(-3, 9)])), m_flMidPoint=fl(P0 + 0x14, uni(0, 1)),
                m_vStartPointOffset=triple(P0 + 0x18, r3(5)), m_vMidPointOffset=triple(P0 + 0x24, r3(5)), m_vEndOffset=triple(P0 + 0x30, r3(5)))
    many = flag(0x520, 0.4)
    if many: path["m_nEndControlPointNumber"] = whole(P0 + 8, R.randint(1, 3)); path["m_nStartControlPointNumber"] = whole(P0, 0)
    return dict(m_fMaxDistance=fin(0x1e8), m_fT=fin(0x360), m_PathParams=path, m_bUseRandomCPs=many, m_vEndOffset=triple(0x524, r3(5)), m_bSaveOffset=flag(0x530)), [0, 2, 15], \
        dict(mask=(1 << 49) - 1 - (4 if R.random() < 0.3 else 0))


if __name__ == "__main__": main()

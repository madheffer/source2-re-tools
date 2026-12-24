"""fields_emu.py for the initializers that were left (PARTICLE_SIM.md 11.17): the plain ones."""
from fields_i_emu import *
from fields_e_emu import remap
CASES.clear()
tier0("V_tanf", 1)
LIST, INIT = OBJS + 0x9000, OBJS + 0xa000
_q = lambda a: struct.unpack('<Q', u.mem_read(a, 8))[0]
hook_import(_q(_q(_q(0x180467980))) + 0x18, lambda uc: None)  # g_pMemAlloc's Free: a transform input's list of points
LOW, HIGH = lambda o: fl(o, R.choice([0.0, uni(-3, 3)])), lambda o: fl(o, uni(-3, 9))
SEEDED = lambda o: dict(m_bDistributeEvenly=flag(o), m_nSeed=whole(o + 4, R.choice([-1, -1, 5, 700])))
ANY = lambda o, d: whole(o, R.choice([d, d, 0, 2, 21, 6, 3, 9]))


@by_strength("RandomScalar")
def scalar(c, at, w):
    a = OUT(0x1f4, 3)
    return dict(m_flMin=LOW(0x1e8), m_flMax=HIGH(0x1ec), m_flExponent=EXPONENT(0x1f0), m_nFieldOutput=a), [a]


@by_strength("RandomAlphaWindowThreshold")
def window(c, at, w):
    return dict(m_flMin=LOW(0x1e8), m_flMax=HIGH(0x1ec), m_flExponent=EXPONENT(0x1f0)), [13]


@by_strength("RandomAlpha")
def alpha(c, at, w):
    a = OUT(0x1e8, 7)
    return dict(m_nFieldOutput=a, m_nAlphaMin=whole(0x1ec, R.choice([0, 255, R.randint(-300, 600)])), m_nAlphaMax=whole(0x1f0, R.choice([0, 255, R.randint(-300, 600)])), m_flAlphaRandExponent=EXPONENT(0x1fc)), [a]


by_strength("RandomRotationSpeed")(rotation(5))


@case("RandomVectorComponent")
def component(c, at, w):
    a = ANY(0x1f0, 0)
    return dict(m_flMin=LOW(0x1e8), m_flMax=HIGH(0x1ec), m_nFieldOutput=a, m_nComponent=whole(0x1f4, R.choice([0, 1, 2, 2, -4, 7]))), [a]


@case("AddVectorToVector")
def add_vector(c, at, w):
    a = ANY(0x1f4, 0); lo, hi = R.choice([([0.0] * 3, [0.0] * 3), (r3(9), r3(9)), ([0.0] * 3, r3(9)), (lambda v: (v, v))(r3(9))])
    return dict(m_vecScale=triple(0x1e8, R.choice([[1.0] * 3, r3(3)])), m_nFieldOutput=a, m_nFieldInput=ANY(0x1f8, 2), m_vOffsetMin=triple(0x1fc, lo), m_vOffsetMax=triple(0x208, hi), m_randomnessParameters=SEEDED(0x214)), [a], dict(reads=(6, 9))


@case("OffsetVectorToVector")
def offset_vector(c, at, w):
    a = ANY(0x1ec, 0)
    return dict(m_nFieldInput=ANY(0x1e8, 0), m_nFieldOutput=a, m_vecOutputMin=triple(0x1f0, r3(9)), m_vecOutputMax=triple(0x1fc, r3(9)), m_randomnessParameters=SEEDED(0x208)), [a], dict(reads=(6, 9))


@case("ChaoticAttractor", runs=(1, 2, 3))
def attractor(c, at, w):
    return dict(m_flAParm=fl(0x1e8, R.choice([F(-0.962963), uni(-3, 3)])), m_flBParm=fl(0x1ec, R.choice([F(2.79114), uni(-3, 3)])), m_flCParm=fl(0x1f0, R.choice([F(1.85185), uni(-3, 3)])), m_flDParm=fl(0x1f4, R.choice([1.5, uni(-3, 3)])),
                m_flScale=fl(0x1f8, uni(-20, 40)), m_flSpeedMin=fl(0x1fc, R.choice([0.0, uni(-30, 50)])), m_flSpeedMax=fl(0x200, R.choice([0.0, uni(-30, 90), uni(0, 1), 1e10])), m_nBaseCP=whole(0x204, R.randint(0, 3)), m_bUniformSpeed=flag(0x208)), [0, 2]


@case("PlaneCull", keep=(1,))
def plane(c, at, w):
    life = [F(R.choice([-1.0, 1.0, 2.5, 0.0])) for _ in w["cur"][0]]; w["cur"][1] = life; at[1] = c.attr(1, 1, life)
    return dict(m_nControlPoint=whole(0x1e8, R.randint(-2, 3)), m_flDistance=fix(0x1f0, uni(-150, 150)) if R.random() < 0.7 else fin(0x1f0), m_bCullInside=flag(0x368)), [1], dict(all=1)


STEPS = lambda o: fix(o, R.choice([0.0, 1.0, 45.0, uni(-5, 5), uni(0, 1)])) if R.random() < 0.6 else fin(o)


@case("QuantizeFloat")
def quantize(c, at, w):
    a = OUT(0x360, 3)
    return dict(m_InputValue=STEPS(0x1e8), m_nOutputField=a), [a]


@case("PositionOffsetToCP")
def offset_cp(c, at, w):
    return dict(m_nControlPointNumberStart=whole(0x1e8, R.randint(-2, 3)), m_nControlPointNumberEnd=whole(0x1ec, R.randint(-2, 3)), m_bLocalCoords=flag(0x1f0)), [0, 2]


@case("PointList")
def points(c, at, w):
    n = R.choice([0, 1, 2, 3, 4, 7]); where = [r3(90) for _ in range(n)]; l = []
    for i in range(n):
        v = where[R.randrange(n)] if R.random() < 0.2 else where[i]; e = dict(m_nControlPoint=R.choice([0, 0, R.randint(0, 3)]), m_bLocalCoords=R.random() < 0.3, m_vOffset=v); l.append(e)
        i32(LIST + 20 * i, e["m_nControlPoint"]); byte(LIST + 20 * i + 4, e["m_bLocalCoords"]); put(LIST + 20 * i + 8, v)
    i32(OBJ + 0x1f0, n); u64(OBJ + 0x1f8, LIST); a = whole(0x1e8, R.choice([0, 0, 0, 2, 21, 15]))
    return dict(m_nFieldOutput=a, m_pointList=l, m_bPlaceAlongPath=flag(0x208, 0.7), m_bClosedLoop=flag(0x209), m_nNumPointsAlongPath=whole(0x20c, R.choice([20, 1, 2, 3, 5, 9, 14, -4]))), list({a, 0, 2}), dict(all=1)


@case("RemapQAnglesToRotation")
def qangles(c, at, w):
    return dict(m_TransformInput=xf(0x1e8)), [4, 12, 20]


@case("RemapInitialVisibilityScalar")
def visibility(c, at, w):
    a = OUT(0x1ec, 7); hi = R.choice([1.0, uni(0, 3)])
    return dict(m_nFieldOutput=a, m_flInputMin=fl(0x1f0, R.choice([0.0, hi, uni(-2, 2)])), m_flInputMax=fl(0x1f4, hi), m_flOutputMin=fl(0x1f8, uni(-2, 2)), m_flOutputMax=fl(0x1fc, uni(-2, 2))), [a]


hook_import(Q + 0x10 + 0xd0, lambda uc: uc.reg_write(XMM[0], 0x3f800000))  # how much of a sphere is seen: 1 in every host of Hammer


@case("SetFloatAttributeToVectorExpression")
def float_from_vectors(c, at, w):
    a = R.choice([3, 3, 7, 16, 4, 12, 5, 10]); n = w["first"] + w["n"]; whole_ = w["first"] == 0 or w["n"] < 16
    A, B = vin(0x1f0), vin(0x8c8)
    for v, o in ((A, 0x1f0), (B, 0x8c8)):
        if whole_: continue
        v.update(type=0); i32(OBJ + o + 0x10, 0)  # past the last particle the dll reads what is left on the stack
    init = [uni(-3, 3) for _ in range(n)]; put(INIT, init + [0.0] * 4); u64(c.BASE + 0x4c8 + 8 * a, INIT); byte(c.BASE + 0x650 + a, 4)
    return dict(m_nExpression=whole(0x1e8, R.choice([0, 1, 2, 3, 4, 5, -1, 6])), m_vInput1=A, m_vInput2=B, m_flOutputRemap=remap(0xfa0), m_nOutputField=whole(0x1118, a), m_nSetMethod=pick(0x111c, METHODS)), [a], dict(all=1, initial={a: init})


def flight(c, at, w):
    """Creation times about the last step, and the time of the last frame (+0x54)."""
    w["prevTime"] = F(w["time"] - w["dt"]); put(c.BASE + 0x54, [w["prevTime"]])
    return R.choice([(1 << 49) - 1] * 5 + [1, 5, 1 << 21 | 1])


@case("CreateWithinCone", 0x180135430, runs=(1, 2))
def cone(c, at, w):
    m = flight(c, at, w); some_ = lambda o, v: fix(o, v) if R.random() < 0.5 else fin(o)
    return dict(m_TransformInput=xf(0x1e8), m_flInnerAngle=some_(0x250, uni(0, 60)), m_flOuterAngle=some_(0x3c8, uni(-90, 400)), m_flSpeed=some_(0x540, uni(-50, 200)), m_flOffset=some_(0x6b8, R.choice([0.0, uni(-40, 40)])),
                m_bCollapseOffset=flag(0x830), m_randomnessParameters=SEEDED(0x834)), [0, 2], dict(mask=m)


@case("CreateWithinCapsuleTransform", 0x180133ee0, runs=(1, 2))
def capsule(c, at, w):
    m = flight(c, at, w); some_ = lambda o, v: fix(o, v) if R.random() < 0.6 else fin(o); a, v = whole(0x1760, R.choice([0, 0, 0, 21, 15])), whole(0x1764, R.choice([2, 2, 2, 21, 15, 19]))
    r = R.choice([(0.0, uni(1, 50)), (uni(0, 9), uni(9, 30)), (0.0, 0.0), (5.0, 5.0)]); h = R.choice([0.0, uni(0, 100), uni(-40, 40)])
    return dict(m_fRadiusMin=some_(0x1e8, r[0]), m_fRadiusMax=some_(0x360, r[1]), m_fHeight=some_(0x4d8, h), m_TransformInput=xf(0x650), m_fSpeedMin=some_(0x6b8, uni(-9, 9)), m_fSpeedMax=some_(0x830, uni(0, 90)),
                m_fSpeedRandExp=fl(0x9a8, R.choice([1.0, 1.0, 2.0, 0.5, 0.25, 3.3, -1.0, 300.0])), m_LocalCoordinateSystemSpeedMin=vin(0x9b0), m_LocalCoordinateSystemSpeedMax=vin(0x1088), m_nFieldOutput=a, m_nFieldVelocity=v), list({0, 2, a} | {v} - {19}), dict(mask=m)


if __name__ == "__main__": main()

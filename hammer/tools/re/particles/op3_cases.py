"""More classes for op2_emu.py (python op2_emu.py out.json rounds seed "" op3_cases): the forces, remaps and control point
operators ported after the older ones. A spec is as in op2_cases.py; `state` is what the function holds from an earlier run."""
import math
from op2_emu import *
from op2_emu import R, F, r3, unit
from op2_cases import between, flag, window, SCALAR

ANY = (0, 0, 2, 2, 4, 21, 23)
cp = lambda: R.randint(0, 3)


def curl_noise(c, w): return dict(f=dict(m_nNoiseType=R.choice([0, 1, 2, 2]), m_vecNoiseFreq=R.choice([VLIT([F(0.02)] * 3), vin(0.3)]), m_vecNoiseScale=vin(900), m_vecOffset=vin(9), m_vecOffsetRate=vin(9),
                                          m_flWorleySeed=fin(ANY, 0, 9), m_flWorleyJitter=R.choice([lit(0.875), fin(ANY, 0, 2)])))


def per_particle_force(c, w): return dict(f=dict(m_flForceScale=fin(ANY, -2, 3), m_vForce=vin(300), m_nCP=R.choice([-1, cp()])))


def ends(a, b):
    lo, hi = between(a, b), between(a, b)
    return R.choice([(lo, hi), (lo, hi), (lo, hi), (lo, lo)])


def remap_dot(c, w):
    a, b = ends(-1, 1); d, e = ends(-1, 4); how = R.choice([{}, {}, dict(m_bUseParticleVelocity=True), dict(m_bUseParticleVelocity=True), dict(m_bUseParticleNormal=True), dict(m_bUseParticleVelocity=True, m_bUseParticleNormal=True)])
    return dict(f=dict(m_nInputCP1=cp(), m_nInputCP2=cp(), m_nFieldOutput=R.choice(SCALAR), m_flInputMin=min(a, b) if flag(0.8) else a, m_flInputMax=max(a, b) if flag(0.8) else b, m_flOutputMin=d, m_flOutputMax=e, m_nSetMethod=R.randint(0, 5), m_bActiveRange=flag(0.4), **how))


def rotate_vector(c, w):
    axis = lambda: R.choice([[0.0, 0.0, 1.0], [0.0] * 3, r3(1), r3(5)])
    return dict(f=dict(m_nFieldOutput=R.choice([21, 21, 0, 2]), m_vecRotAxisMin=axis(), m_vecRotAxisMax=axis(), m_flRotRateMin=between(-400, 400), m_flRotRateMax=between(-400, 400), m_bNormalize=flag(), m_flScale=R.choice([lit(1), fin(ANY, 0, 3)])))


def remap_cp_vector(c, w):
    rate = R.choice([0.0, 0.0, between(0.01, 1)]); t = w["time"]; p, at, a, b = cp(), None, window(0, max(t, 0.1)), None
    f = dict(m_nCPInput=p, m_nFieldOutput=R.choice([0, 0, 2, 6, 21, 22]), m_nLocalSpaceCP=R.choice([-1, cp()]), m_vInputMin=r3(200), m_vInputMax=r3(200), m_vOutputMin=r3(9), m_vOutputMax=r3(9), m_flInterpRate=rate,
             m_nSetMethod=R.randint(0, 5), m_bOffset=flag(), m_bAccelerate=flag(0.4))
    if flag(0.2): f["m_vInputMax"] = f["m_vInputMin"]
    if flag(): f.update(m_flStartTime=a[0], m_flEndTime=a[1])
    k = dict(f=f)
    if flag(0.7):
        at = w["cps"][p][0] if flag(0.7) else r3(200); since = F(t - between(0, 1)); k["state"] = dict(cpToVector=dict(at=at, time=since)); k["before"] = lambda: put(SEED, at + [since])
    else: k["state"] = dict(cpToVector=dict(at=None, time=t))
    return k


def cp_orientation(c, w):
    turn = R.choice([[0.0] * 3, r3(180), r3(180)])
    return dict(f=dict(m_bUseWorldLocation=flag(), m_bRandomize=flag(0.4), m_bSetOnce=flag(0.3), m_nCP=R.choice([0, 1, 2, 5, 70]), m_nHeadLocation=cp(), m_vecRotation=turn, m_vecRotationB=r3(180), m_flInterpolation=R.choice([lit(1), lit(1), lit(unit()), once(-0.5, 1.5)])))


def cp_positions(c, w): return dict(f=dict(m_bUseWorldLocation=flag(0.3), m_bOrient=flag(), m_bSetOnce=flag(0.3), m_nCP1=R.choice([0, 1, 7]), m_nCP2=R.choice([2, 63]), m_nCP3=R.choice([3, 3, 9]), m_nCP4=4, m_nHeadLocation=cp(),
                                          m_vecCP1Pos=r3(99), m_vecCP2Pos=r3(99), m_vecCP3Pos=r3(99), m_vecCP4Pos=r3(99)))


def cp_distance(c, w):
    a, b = ends(0, 500); d, e = ends(-2, 9)
    return dict(f=dict(m_nStartCP=cp(), m_nEndCP=cp(), m_nOutputCP=R.choice([0, 3, 9, 77]), m_nOutputCPField=R.randint(-1, 3), m_bSetOnce=flag(0.2), m_flInputMin=a, m_flInputMax=b, m_flOutputMin=d, m_flOutputMax=e,
                       m_flMaxTraceLength=R.choice([-1.0, between(10, 400)]), m_flLOSScale=between(0, 2), m_bLOS=flag(0.6), m_nTraceSet=R.randint(0, 3), m_nSetParent=R.randint(0, 2)), depth=R.randint(0, 2), frac=R.choice([1.0, unit()]))


def remap_cp_scalar(c, w):
    a, b = ends(-200, 200); d, e = ends(-1, 4); t0, t1 = R.choice([(-1.0, -1.0), (-1.0, 2.0), window(0, w["time"]), window(0, w["time"])])
    k = dict(f=dict(m_nCPInput=cp(), m_nFieldOutput=R.choice(SCALAR), m_nField=R.randint(-1, 3), m_flInputMin=a, m_flInputMax=b, m_flOutputMin=d, m_flOutputMax=e, m_flStartTime=t0, m_flEndTime=t1, m_nSetMethod=R.randint(0, 5), m_flInterpRate=R.choice([0.0, 0.0, between(0.05, 3)])))
    if flag(0.7):
        at = w["cps"][k["f"]["m_nCPInput"]][0][min(max(k["f"]["m_nField"], 0), 2)]; v = R.choice([at, at, between(-99, 99)]); when = F(w["time"] - R.uniform(0, 2))
        k["before"] = lambda: put(SEED, [v, when]); k["state"] = dict(cpToScalar=dict(v=v, time=when))
    return k


def calculate(c, w):
    s = lambda: R.choice([0.0, 0.0, 1.0, between(-2, 2)])
    at = lambda none: dict(m_controlPointNameString=R.choice([-1, cp(), cp(), cp()]) if none else cp(), m_vOffsetFromControlPoint=r3(9), m_bOffsetInLocalSpace=flag())
    return dict(f=dict(m_vStartValue=r3(9), m_nFieldInput1=R.choice([0, 2, 6, 21]), m_flInputScale1=s(), m_nFieldInput2=R.choice([0, 2, 6, 21]), m_flInputScale2=s(), m_nControlPointInput1=at(True), m_flControlPointScale1=s(),
                       m_nControlPointInput2=at(False), m_flControlPointScale2=s(), m_nFieldOutput=R.choice([0, 2, 6, 21, 21, 21]), m_vFinalOutputScale=R.choice([[1.0] * 3, r3(2), [0.0] * 3])))


def point_at(c, w):
    a, b = cp(), cp()
    if flag(0.3): w["cps"][a][0][:2] = w["cps"][b][0][:2]; put(c.CPS + 0xe0 * a, w["cps"][a][0])  # one above the other
    return dict(f=dict(m_nInputCP=a, m_nOutputCP=b, m_flInterpolation=R.choice([lit(1), lit(unit()), once(-0.5, 1.5)]), m_b2DOrientation=flag(0.3), m_bAvoidSingularity=flag(), m_bPointAway=flag(0.3)))


def orient_2d(c, w): return dict(f=dict(m_vecInput=R.choice([VLIT([0.0, 0.0, 1.0]), VLIT([0.0, 1.0, 1.0]), vin(9), vin(9), vin(9)]), m_flRotOffset=between(-200, 200), m_flSpinStrength=R.choice([1.0, unit()]), m_nFieldOutput=R.choice([4, 12, 20])))


def cull(c, w):
    a, b = sorted((unit(), unit()))
    return dict(f=dict(m_flCullPerc=R.choice([0.5, 1.0, unit()]), m_flCullStart=R.choice([0.0, a]), m_flCullEnd=R.choice([1.0, b]), m_flCullExp=R.choice([1.0, between(0.1, 4)])))


def distance_cull(c, w):
    k = dict(f=dict(m_nControlPoint=cp(), m_vecPointOffset=R.choice([[0.0] * 3, r3(40)]), m_flDistance=R.choice([lit(between(0, 300)), lit(0), once(0, 300)]), m_bCullInside=flag(), m_nAttribute=R.choice([0, 0, 0, 2])))
    a, b = r3(200), r3(200); lo, hi = [min(x) for x in zip(a, b)], [max(x) for x in zip(a, b)]; byte(c.BASE + 0x8c2, 0)
    if flag(0.7): k["box"] = [lo, hi]; put(c.BASE + 0x210, lo + hi); byte(c.BASE + 0x8c2, 8)
    return k


def remap_part():
    """The map of a CParticleRemapFloatInput: direct, times, remapped, notched, rounded, a least or greatest value, remainder."""
    a, b = between(-2, 2), between(-2, 2); m = R.choice([0, 0, 0, 1, 2, 5, 6, 7, 8, 9])
    return dict(m_nMapType=m, m_flMultFactor=between(-3, 3), m_flInput0=a, m_flInput1=b, m_flOutput0=between(-3, 3), m_flOutput1=between(-3, 3), m_nInputMode=R.randint(0, 1), m_flNotchedRangeMin=min(a, b),
                m_flNotchedRangeMax=max(a, b), m_flNotchedOutputOutside=between(-3, 3), m_flNotchedOutputInside=between(-3, 3), m_nRoundType=R.randint(0, 2), m_flCompareValue=between(-3, 3))


def scalar_expression(c, w):
    a = fin(ANY, -3, 9)
    return dict(f=dict(m_nExpression=R.randint(-1, 10), m_flInput1=a, m_flInput2=R.choice([a, fin(ANY, -3, 9), fin(ANY, -3, 9), lit(0)]), m_flOutputRemap=remap_part(), m_nOutputField=R.choice(SCALAR), m_nSetMethod=R.randint(0, 5)))


ALL = (0, 2, 6, 21, 3, 4, 7, 10, 12, 16, 20)
def distance_to(c, w):
    near = R.choice([lit(0), lit(between(0, 90)), fin(ANY, 0, 90)]); k = dict(f=dict(m_nFieldOutput=R.choice(SCALAR), m_flInputMin=near, m_flInputMax=R.choice([near, lit(between(60, 400)), fin(ANY, 60, 400)]), m_flOutputMin=fin(ANY, -1, 3), m_flOutputMax=fin(ANY, -1, 3),
        m_TransformStart=tin((2, 2, 2, 2, 0)), m_bLOS=flag(0.4), m_nTraceSet=R.randint(0, 3), m_flMaxTraceLength=R.choice([-1.0, between(10, 30000)]), m_flLOSScale=between(0, 2), m_nSetMethod=R.randint(0, 5), m_bActiveRange=flag(0.4), m_bAdditive=flag(0.3),
        m_vecComponentScale=R.choice([VLIT([1.0] * 3), VLIT(r3(1)), vin(1)])))
    if k["f"]["m_bLOS"]: k["frac"] = R.choice([1.0, unit()])
    n = w["first"] + w["n"]; at = struct.unpack("<Q", u.mem_read(c.BASE + 0x2d8, 8))[0]
    for p in range(n, (n + 3) & ~3): put(at + 48 * (p >> 2) + 4 * (p & 3), [float("nan")])  # lanes past the count out of every range
    return k


SPECS = dict(DistanceToTransform=distance_to,
             SetAttributeToScalarExpression=scalar_expression,
             LerpToOtherAttribute=lambda c, w: dict(f=dict(m_flInterpolation=R.choice([lit(1), lit(unit()), fin(ANY, 0, 1)]), m_nFieldInputFrom=R.choice(ALL), m_nFieldInput=R.choice(ALL), m_nFieldOutput=R.choice(ALL))),
             Cull=cull, DistanceCull=distance_cull,
             PlaneCull=lambda c, w: dict(f=dict(m_nPlaneControlPoint=cp(), m_vecPlaneDirection=R.choice([VLIT([0.0, 0.0, 1.0]), VLIT(r3(3)), VLIT(r3(3)), VLIT([0.0] * 3)]), m_bLocalSpace=flag(), m_flPlaneOffset=R.choice([0.0, between(-99, 99)]))),
             PointVectorAtNextParticle=lambda c, w: 1 / (w["first"] + w["n"] - 1) and dict(f=dict(m_nFieldOutput=R.choice([21, 21, 6, 0]), m_flInterpolation=R.choice([lit(1), lit(unit()), fin(ANY, 0, 1)]), m_bPrevious=flag())),
             MovementRotateParticleAroundAxis=lambda c, w: dict(f=dict(m_vecRotAxis=R.choice([VLIT([0.0, 0.0, 1.0]), VLIT([0.0] * 3), VLIT(r3(3)), VLIT(r3(3))]), m_flRotRate=R.choice([lit(180), once(-900, 900)]), m_TransformInput=tin((2, 2, 2, 2, 0)), m_bLocalSpace=flag())),
             RemapCPtoScalar=remap_cp_scalar, CalculateVectorAttribute=calculate, SetCPOrientationToPointAtCP=point_at, OrientTo2dDirection=orient_2d,
             NormalizeVector=lambda c, w: dict(f=dict(m_nFieldOutput=R.choice([0, 2, 6, 21]), m_flScale=R.choice([1.0, between(-3, 9)]))), SetCPtoVector=lambda c, w: dict(f=dict(m_nCPInput=cp(), m_nFieldOutput=R.choice([0, 2, 6, 21]))),
             RemapControlPointOrientationToRotation=lambda c, w: dict(f=dict(m_nCP=cp(), m_nFieldOutput=R.choice([4, 12, 20]), m_flOffsetRot=between(-7, 7), m_nComponent=R.randint(0, 2))),
             RemapTransformOrientationToRotations=lambda c, w: dict(f=dict(m_TransformInput=tin((2, 2, 2, 2, 0)), m_vecRotation=r3(180), m_bUseQuat=flag(), m_bWriteNormal=flag())),
             SetFloatCollection=lambda c, w: dict(f=dict(m_InputValue=R.choice([lit(between(-3, 3)), once(-3, 9)]), m_nOutputField=R.choice(SCALAR), m_nSetMethod=R.randint(0, 5), m_Lerp=R.choice([lit(1), lit(unit()), once(-0.5, 1.5)]))),
             SetControlPointOrientation=cp_orientation, SetControlPointPositions=cp_positions, DistanceBetweenCPsToCP=cp_distance, CurlNoiseForce=curl_noise, PerParticleForce=per_particle_force, RemapDotProductToScalar=remap_dot, RotateVector=rotate_vector, RemapCPtoVector=remap_cp_vector)

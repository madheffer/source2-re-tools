"""The random fields op2_emu.py gives each class: a function of the collection and its world, answering {f: the fields as a
document holds them, strength: when the case fixes it, before / after: more to set up or to record}."""
import math
from op2_emu import *
from op2_emu import R, F, r3, unit

between = lambda lo, hi: F(R.uniform(lo, hi))
flag = lambda p=0.5: R.random() < p
ROLLS = (4, 12, 20)
SCALAR = (3, 4, 5, 7, 10, 12, 16, 18, 20)


def window(lo, hi):
    a, b = sorted((between(lo, hi), between(lo, hi)))
    return a, b


def movement(c, w):
    B, n = c.BASE, R.choice([0, 0, 1, 2]); forces, L, at = [], SCR + 0xc00, HEAP + 0xa8_0000
    for i in range(n):
        f = dict(m_flStartLerpTime=0.0, m_StartingForce=r3(500), m_flEndLerpTime=between(1, 9), m_EndingForce=r3(500))
        ready("C_OP_TimeVaryingForce", at + 0x4000 * i, f, B); u64(L + 8 * i, at + 0x4000 * i); u64(L + 0x40 + 8 * i, 0); forces.append(dict(cls="TimeVaryingForce", f=f))
    k = dict(m_Gravity=vonce(600), m_fDrag=R.choice([lit(0), lit(0.1), lit(1.0), lit(-0.5), lit(unit()), once(0, 1)]), m_nMaxConstraintPasses=3, m_bUseNewCode=flag(0.4))
    if flag(0.6): k["m_massControls"] = dict(m_nMassMode=R.choice([0, 2]), m_flRadius=R.choice([lit(4), fin((0, 21, 2), 1, 9)]), m_flNominalRadius=R.choice([lit(1), fin((0, 2), 1, 9)]), m_flScale=R.choice([lit(1), fin((0, 2, 21), 1, 5)]))

    def before(): i32(DEF + 0x70, n); u64(DEF + 0x78, L); u64(DEF + 0x138, L + 0x40)
    return dict(f=k, forces=forces, before=before)


def decay(c, w): return dict(f=dict(m_bRopeDecay=flag(0.4)))


def fade_and_kill(c, w):
    a, b = window(0, 0.6); d, e = window(0.4, 1.2)
    return dict(f=dict(m_flStartFadeInTime=R.choice([0.0, a]), m_flEndFadeInTime=b, m_flStartFadeOutTime=d, m_flEndFadeOutTime=e, m_flStartAlpha=between(0, 1.5), m_flEndAlpha=between(0, 1)))


def interpolate_radius(c, w):
    a, b = window(0, 1.2)
    return dict(f=dict(m_flStartTime=R.choice([0.0, a]), m_flEndTime=R.choice([1.0, b, F(a + 0.01)]), m_flStartScale=between(0, 3), m_flEndScale=between(0, 3), m_bEaseInAndOut=flag(0.3), m_flBias=R.choice([0.5, 0.0, 1.0, -0.2, unit(), unit()])))


def colour(c, w):
    a, b = window(0, 1.2)
    return dict(f=dict(m_ColorFade=[R.randint(0, 255) for _ in range(3)] + [255], m_flFadeStartTime=R.choice([0.0, a]), m_flFadeEndTime=R.choice([1.0, b, a]), m_nFieldOutput=R.choice([6, 6, 22]), m_bEaseInOut=flag()))


def random_window():
    a, b = window(0, 0.5); d, e = window(0.3, 1.2)
    return dict(m_flStartTime_min=R.choice([0.0, a]), m_flStartTime_max=R.choice([0.0, b]), m_flEndTime_min=R.choice([1.0, d]), m_flEndTime_max=R.choice([1.0, e]), m_bProportionalOp=flag(0.7))


def oscillate_scalar(c, w): return dict(f=dict(random_window(), m_nField=R.choice(SCALAR), m_RateMin=between(-5, 5), m_RateMax=between(-5, 5), m_FrequencyMin=between(0, 3), m_FrequencyMax=between(0, 3),
                                               m_bProportional=flag(), m_flOscMult=between(-1, 4), m_flOscAdd=between(-1, 1)))


def oscillate_vector(c, w): return dict(f=dict(random_window(), m_nField=R.choice([0, 0, 2, 6, 21, 22]), m_RateMin=r3(9), m_RateMax=r3(9), m_FrequencyMin=r3(3), m_FrequencyMax=r3(3), m_bOffset=flag(), m_bProportional=flag(),
                                               m_flOscMult=R.choice([lit(2), fin((0, 2, 21), 0, 3)]), m_flOscAdd=R.choice([lit(0.5), fin((0, 2, 21), 0, 1)]), m_flRateScale=R.choice([lit(1), fin((0, 2, 21), 0, 3)])))


def spin(c, w): return dict(f=dict(m_nSpinRateDegrees=R.choice([0, 1, 2, 20, 120, -30, 900]), m_nSpinRateMinDegrees=R.choice([0, 0, 1, -5, 40]), m_fSpinRateStopTime=R.choice([0.0, 0.0, 1.0, unit()])))


def fade(way):
    def one(c, w):
        a, b = window(0, R.choice([1, 4])); eq = flag()
        f = {f"m_flFade{way}TimeMin": R.choice([a, a, 0.0]) if eq else a, f"m_flFade{way}TimeExp": R.choice([1.0, 0.5, 2.0, -0.5, 0.75, 3.3, 300.0]), "m_bProportional": flag()}
        f[f"m_flFade{way}TimeMax"] = f[f"m_flFade{way}TimeMin"] if eq else b
        if way == "Out": f.update(m_bEaseInAndOut=flag(), m_flFadeBias=R.choice([0.5, 0.0, 0.75, 1.0, -1.0, 0.2]))
        return dict(f=f)
    return one


def position_lock(c, w):
    """The context: none yet (the point's last frame counts), or where the last run left it, near or far."""
    f = dict(m_TransformInput=tin((2, 2, 2, 2, 0)), m_flRange=R.choice([0.0, 0.0, 8.0, between(50, 400)]), m_flRangeBias=R.choice([lit(0.5), lit(0), lit(1.2), lit(unit())]), m_flJumpThreshold=R.choice([512.0, 512.0, 0.0, 100.0]),
             m_flPrevPosScale=R.choice([1.0, 1.0, 0.0, unit()]), m_bLockRot=flag(), m_vecScale=R.choice([dict(m_nType=0, m_vLiteralValue=[1.0, 1.0, 1.0]), vonce(2)]))
    if flag(0.6):
        a, b = window(0, 0.5); d, e = window(0.3, 1.2)
        f.update(m_flStartTime_min=a, m_flStartTime_max=b, m_flStartTime_exp=R.choice([1.0, 0.5, 3.0]), m_flEndTime_min=d, m_flEndTime_max=e, m_flEndTime_exp=R.choice([1.0, 2.0, -0.25]))
    k = dict(f=f)
    for i in range(4): byte(c.CPS + 0xe0 * i + 0x90, 3)
    if flag():
        a, b = R.uniform(0, 6), R.uniform(-1.5, 1.5); x, y = [math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), -math.sin(b)], [-math.sin(a), math.cos(a), 0.0]
        z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]; at, s = r3(200), R.choice([1.0, 1.0, 1.7])
        k["last"] = dict(pos=at, m=[F(v) for r in range(3) for v in (x[r] * s, y[r] * s, z[r] * s, at[r])])
        k["before"] = lambda: (byte(SEED, 1), put(SEED + 4, at), put(SEED + 0x10, k["last"]["m"]))
    return k


each = lambda lo, hi: R.choice([lit(between(lo, hi)), fin((0, 2, 21, 24), lo, hi), fin((0, 2, 21, 24), lo, hi)])
SPECS = dict(PositionLock=position_lock, BasicMovement=movement, Decay=decay, FadeAndKill=fade_and_kill, InterpolateRadius=interpolate_radius, ColorInterpolate=colour,
             AlphaDecay=lambda c, w: dict(f=dict(m_flMinAlpha=between(0, 0.5))), RadiusDecay=lambda c, w: dict(f=dict(m_flMinRadius=between(0, 5))),
             VelocityDecay=lambda c, w: dict(f=dict(m_flMinVelocity=between(0, 200))),
             OscillateScalar=oscillate_scalar, OscillateVector=oscillate_vector,
             RampScalarLinear=lambda c, w: dict(f=dict(random_window() if flag(0.8) else {}, m_nField=R.choice(SCALAR), m_RateMin=between(-9, 9), m_RateMax=between(-9, 9))),
             RampScalarLinearSimple=lambda c, w: dict(f=dict(m_nField=R.choice(SCALAR), m_Rate=between(-9, 9), m_flStartTime=R.choice([0.0, between(0, 0.5)]), m_flEndTime=R.choice([1.0, between(0.4, 1)]))),
             Spin=spin, SpinYaw=spin, SpinUpdate=lambda c, w: dict(f={}), FadeIn=fade("In"), FadeOut=fade("Out"),
             FadeInSimple=lambda c, w: dict(f=dict(m_nFieldOutput=R.choice([7, 7, 16, 3]), m_flFadeInTime=R.choice([0.25, between(0, 1)]))),
             FadeOutSimple=lambda c, w: dict(f=dict(m_nFieldOutput=R.choice([7, 7, 16, 3]), m_flFadeOutTime=R.choice([0.25, between(0, 1)]))),
             SetFloat=lambda c, w: dict(f=dict(m_nOutputField=R.choice(SCALAR), m_nSetMethod=R.randint(0, 5), m_InputValue=each(-3, 9), m_Lerp=R.choice([lit(1), each(-0.5, 1.5)]))),
             ClampScalar=lambda c, w: dict(f=dict(m_nFieldOutput=R.choice(SCALAR), m_flOutputMin=each(-3, 3), m_flOutputMax=each(0, 9))),
             LerpScalar=lambda c, w: dict(f=dict(m_nFieldOutput=R.choice(SCALAR), m_flOutput=each(-3, 9), m_flStartTime=R.choice([0.0, 0.0, 0.5, between(0, 0.5)]), m_flEndTime=R.choice([1.0, 0.5, between(0.4, 1)]))),
             MaxVelocity=lambda c, w: dict(f=dict(m_flMaxVelocity=each(0, 300), m_flMinVelocity=R.choice([lit(0), lit(5), each(-50, 200)]))))

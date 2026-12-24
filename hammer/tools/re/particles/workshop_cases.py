"""More fields for op2_emu.py, as op2_cases.py: the operators that workshop maps use (operators-workshop.vectors.json).

    python op2_emu.py <out.json> [rounds] [seed] "" workshop_cases   (HAMMER_BINARIES holds hammer_20261124.dll too: ModelCull asks its
    tool scene's own answer, 0x18146b960, which reads nothing but the code beside it)
"""
from rare_cases import *
from rare_cases import R, F, r3, unit
from op4_cases import at_kid, calls
import hitbox_world as W
from op5_cases import QUERY, now as ANSWER
import emu_base as E

HUGE = 3.4028234663852886e38
RATIO = lambda: R.choice([lit(1), lit(unit()), fin(lo=-0.3, hi=1.4)])
def rewrite(c, w, a, vals, first=False):
    """An attribute's values after the collection was made."""
    w["init" if first else "cur"][a] = vals; c.next = AREA + (a + (49 if first else 0)) * STEP; at = c.next; c.attr(47, 3 if a in VEC else 1, vals if a not in INT else [0.0] * len(vals))
    if a in INT: i32(at, *vals)
    u64(c.BASE + 0x2d8 + 8 * 47, AREA + 47 * STEP); byte(c.BASE + 0x460 + 47, 4)
def points_at(c, w, i, p): w["cps"][i][0] = p; put(c.CPS + 0xe0 * i, p)
floats_at = lambda at, n: list(struct.unpack("<%dI" % n, u.mem_read(at, 4 * n)))


# ---- a tool scene's own answers (hammer.dll: about a model 0x18146b960, about water 0x18146e390 while pet_preview_underwater is set), its
# code mapped away from particles.dll's
HAMMER = 0x2_0000_0000
_h = pefile.PE(os.path.join(E.BIN, "hammer_20261124.dll"), fast_load=True).get_memory_mapped_image()
u.mem_map(HAMMER, (len(_h) + 0xfff) & ~0xfff); u.mem_write(HAMMER, _h); u64(Q + 0x10 + 0x28, HAMMER + 0x146b960)
for slot in (0x180467960, 0x1804678b0): hook_import(slot, lambda uc: None)  # CUtlString's Set and FreeMemoryBlock: the set's name goes along unread
MINE = HAMMER + 0x1000_0000; u.mem_map(MINE, 0x4000); SCENE, CONVAR = MINE, MINE + 0x800; u64(SCENE, SCENE + 0x10); u64(SCENE + 0x10 + 0x260, HAMMER + 0x146e390); u64(HAMMER + 0x2757220, CONVAR)
FREE = MINE + 0xc00; u64(0x180467980, FREE); u64(FREE, FREE + 8); u64(FREE + 8, FREE + 0x10); hook_import(FREE + 0x28, lambda uc: None)
for slot in (*range(0x10, 0x28, 8), *range(0x30, 0xa0, 8)): hook_import(FREE + slot, lambda uc: uc.reg_write(UC_X86_REG_RAX, MINE + 0x2000))  # one block, for the one value a case makes


def short_lives(c, w):
    rewrite(c, w, 1, [F(R.choice([0.0, R.uniform(0, 3), R.uniform(0, 9)])) for _ in range(w["n"])])


def lerp_vector(c, w):
    a, b = window(0, 1.1)
    if flag(0.15): b = a = R.choice([0.0, a])
    return dict(f=dict(m_nFieldOutput=R.choice(VECS), m_vecOutput=r3(20), m_flStartTime=R.choice([0.0, a]) if a != b else a, m_flEndTime=R.choice([1.0, b]) if a != b else b, m_nSetMethod=R.choice(METHODS)))


def water(c, w):
    i = cp(); wet = flag(0.75); t = w["time"]
    if flag(0.7): points_at(c, w, i, [*r3(200)[:2], between(-90, 8)])
    if flag(0.1): points_at(c, w, i, [17000.0, 0.0, -20.0])
    held = dict(next=R.choice([-HUGE, 0.0, F(t - 0.1), F(t + 1)]), moving=R.choice([-HUGE, F(t - 1), F(t + 1)]), at=R.choice([[0.0] * 3, r3(9)]))
    def before(): u64(c.BASE + 0x1d8, SCENE); byte(CONVAR + 0x58, int(wet)); put(SEED, [held["next"], held["moving"], *held["at"]])
    def after(): u64(c.BASE + 0x1d8, Q); x = floats_at(SEED, 5); return dict(leaves=dict(looked=x))
    return dict(f=dict(m_nSourceCP=i, m_nDestCP=R.choice([1, 5, 70]), m_nFlowCP=R.choice([-1, 2, 6]), m_nActiveCP=R.choice([-1, 3, 7]), m_nActiveCPField=R.randint(-1, 3), m_flRetestRate=R.choice([lit(-1), lit(0.5), once(-1, 3)]), m_bAdaptiveThreshold=flag()),
                query=dict(wind=[0.0] * 3, gravity=[0.0] * 3, water=wet, own=[0.0] * 3), state=dict(looked=held), before=before, after=after)


def normal_lock(c, w):
    k = dict(f=dict(m_nControlPointNumber=cp()))
    if flag(0.7):  # any matrix of an earlier run: another point's axes
        e = w["cps"][cp()]; m = [v for r in range(3) for v in (e[1][r], e[2][r], e[3][r], e[0][r])]
        k["state"] = dict(lastMatrix=m); k["before"] = lambda: (put(SEED, m), byte(SEED + 0x30, 1))
    else: k["before"] = lambda: byte(SEED + 0x30, 0)
    k["after"] = lambda: dict(leaves=dict(lastMatrix=floats_at(SEED, 12)))
    return k


def onto_points(c, w):
    n = w["n"]; still(c, w)
    if flag(0.3): v = w["cur"][21]; rewrite(c, w, 21, [[0.0] * 3 if flag(0.3) else x for x in v])
    return dict(depth=R.randint(0, 2), f=dict(m_nChildGroupID=0, m_nFirstControlPoint=R.choice([0, 1, 5, 58, 70, -2]), m_nNumControlPoints=R.choice([1, 3, 12, 80]), m_nFirstSourcePoint=R.choice([0, 0, 1, R.randint(0, n + 1)]), m_bReverse=flag(),
                m_bSetOrientation=flag(0.8), m_nOrientationMode=R.choice([0, 1, 2, 2, -1]), m_nSetParent=R.randint(0, 2)))


def hsv(c, w):
    rgb = lambda: R.choice([[0.0] * 3, [255.0] * 3, [F(R.randint(0, 255)) for _ in range(3)], [F(R.randint(0, 255)) for _ in range(3)], [F(R.randint(0, 255)) for _ in range(3)]])
    i, j = R.sample(range(4), 2); points_at(c, w, i, rgb()); points_at(c, w, j, [R.choice([1.0, 1.0, 1.0, 0.0, -2.0]), 0.0, 0.0])
    if flag(0.1): i = j
    return dict(f=dict(m_nColorCP=i, m_nColorGemEnableCP=j, m_nOutputCP=R.choice([2, 5, 62, 90]), m_DefaultHSVColor=[int(v) for v in rgb()]))


def pin(c, w):
    n, t = w["n"], w["time"]; which = R.randint(0, 2); kind = R.choice([-1, 0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11]); at = cp(); ids = R.sample(range(1, 900), n); rewrite(c, w, 11, ids)
    old = R.randrange(n) if n else 0
    s = dict(broken=flag(0.05), rest=R.choice([-1.0, -1.0, between(1, 200)]), at=R.choice([-1, old]), other=R.choice([-1, 0]), id=R.choice([-1, 5000, ids[old], ids[old], ids[n - 1]]), made=R.choice([[HUGE] * 3, r3(300)]))
    box = [[between(-100, 0) for _ in range(3)], [between(0, 100) for _ in range(3)]]
    if flag(0.5): rewrite(c, w, 0, [[F(x + R.uniform(-3, 3)) for x in p] for p in w["cur"][0]], True)
    number = R.choice([lit(0), lit(0), lit(R.randint(-3, n + 2)), once(-2, n + 2)])
    f = dict(m_nControlPointNumber=R.choice([at, at, at, 70, -1]), m_vecOffset=R.choice([VLIT([0.0] * 3), vonce(30)]), m_bOffsetLocal=flag(), m_nParticleSelection=which, m_nParticleNumber=number, m_nPinBreakType=kind,
             m_flBreakDistance=R.choice([lit(1.75), lit(1.0), lit(-1), once(0, 3)]), m_flBreakSpeed=R.choice([lit(1000), once(0, 9000)]), m_flAge=once(0, F(2 * t) + 0.1), m_nBreakControlPointNumber=R.choice([-1, 0, 1, 2, 3, 3]), m_nBreakControlPointNumber2=R.choice([-1, 0, 1, 2, 3, 3]),
             m_flBreakValue=once(0, 2), m_flInterpolation=RATIO(), m_bRetainInitialVelocity=flag())
    def before(): byte(SEED, int(s["broken"])); put(SEED + 4, [s["rest"]]); i32(SEED + 8, s["at"], s["other"], s["id"]); put(SEED + 0x14, s["made"]); put(c.BASE + 0x210, box[0] + box[1])
    def after(): x = floats_at(SEED + 0x14, 3); q = struct.unpack("<3i", u.mem_read(SEED + 8, 12)); return dict(leaves=dict(pin=[U32(float(u.mem_read(SEED, 1)[0])), floats_at(SEED + 4, 1)[0], *(U32(float(v)) for v in q), *x]))
    return dict(f=f, box=box, state=dict(pin=s), before=before, after=after)


def percentage(c, w):
    return dict(f=dict(m_nFieldOutput=R.choice(SCALAR), **span("m_flInputMin", "m_flInputMax", -1, 2), **span("m_flOutputMin", "m_flOutputMax", -3, 9), m_TransformStart=tin(), m_TransformEnd=tin(), m_nSetMethod=R.choice(METHODS), m_bActiveRange=flag(0.4), m_bRadialCheck=flag()))


def offset_percentage(c, w):
    a, b = cp(), cp()
    if flag(0.1): b = a
    return dict(f=dict(m_nStartCP=a, m_nEndCP=b, m_nOffsetCP=cp(), m_nOuputCP=R.choice([4, 1, 70]), m_nInputCP=cp(), m_vecOffset=r3(40), m_bScaleOffset=flag(), m_bRadialCheck=flag(), m_flInputBias=R.choice([0.5, 0.0, 1.0, unit(), unit()]), **span("m_flInputMin", "m_flInputMax", -1, 2)))


def clamp_count(c, w): return dict(f=dict(m_nCount=R.choice([lit(R.randint(-1, w["n"] + 2)), once(0, w["n"] + 1)])))


def trigger(w):
    t = w["time"]; s = dict(begun=flag(0.85), size=R.randint(0, 3), fired=R.randint(0, 4), next=R.choice([-1.0, F(t - 0.1), F(t + 0.5), t]))
    f = dict(m_nChildGroupID=R.choice([3, 3, 0]), m_flClusterRefireTime=once(0, 2), m_flClusterSize=R.choice([lit(R.randint(0, 4)), once(0, 5)]), m_flClusterCooldown=once(0, 5), m_bLimitChildCount=flag())
    return f, lambda: (byte(SEED, int(s["begun"])), i32(SEED + 4, s["size"], s["fired"]), put(SEED + 12, [s["next"]])), dict(trigger=s), flag(0.1)


def triggered(c, w):
    if flag(0.3): i32(c.BASE + 0x74, 1, 1); w["n"] = 1
    k = on_collections(trigger)(c, w); done = k["after"]
    def after(): x = struct.unpack("<iiI", u.mem_read(SEED + 4, 12)); return dict(done(), leaves=dict(trigger=[U32(float(u.mem_read(SEED, 1)[0])), U32(float(x[0])), U32(float(x[1])), x[2]]))
    k["after"] = after; return k


def cycle(c, w):
    if flag(): short_lives(c, w)
    a, b = cp(-1), cp(-1); i = R.choice([-1, -1, 0, 1, 2, 3])
    if i >= 0: points_at(c, w, i, [R.choice([0.0, 1.0, between(-4, 4), F(R.randint(-3, 6))]) for _ in range(3)])
    return dict(f=dict(m_nDestField=R.choice(SCALAR), m_flStartValue=between(-3, 3), m_flEndValue=between(-3, 9), m_flCycleTime=R.choice([1.0, 0.0, between(0, 3)]), m_bDoNotRepeatCycle=flag(), m_bSynchronizeParticles=flag(), m_nCPScale=i, m_nCPFieldMin=R.randint(-1, 2),
                       m_nCPFieldMax=R.randint(-1, 2), m_nSetMethod=R.choice(METHODS)))


def object_scale(c, w):
    s = R.choice([1.0, between(0, 4)]); ANSWER["scale"] = s
    def before(): u64(c.BASE + 0x1d8, QUERY)
    def after(): u64(c.BASE + 0x1d8, Q); return {}
    return dict(f=dict(m_nCPInput=cp(), m_nCPOutput=R.choice([1, 5, 63])), objectScale=s, before=before, after=after)


hook_import(QUERY + 0x10 + 0xc8, lambda uc: set_xmm_f(0, ANSWER["scale"]))


def finished(c, w):
    """The system's particles past their lives or not, one emitter that may or may not go on, children as on_collections makes them."""
    n, t, dt = w["n"], w["time"], w["dt"]; rewrite(c, w, 1, [F(max(0.0, t - b + R.choice([R.uniform(-1, 0.9), R.uniform(-1, 0.9), 1.5 if flag(0.1) else 0.0]) * dt)) for b in w["cur"][8]])
    more, off = flag(0.3), flag(0.3); kids = [dict(group=0, at=[0.0] * 3, time=1.0, stop=R.choice([0, 0x20])) for _ in range(R.randint(0, 3))]; done = flag(0.1); em, vt = SCR + 0xd00, SCR + 0xd80
    def before():
        calls.clear(); byte(SEED, int(done)); i32(DEF + 0x28, 1); u64(DEF + 0x30, SCR + 0xcf0); u64(DEF + 0xf0, SCR + 0xce0); u64(SCR + 0xcf0, em); i32(SCR + 0xce0, 0); u64(em, vt); byte(em + 0x1ba, int(off)); ANSWER["more"] = more
    def after():
        i32(DEF + 0x28, 0); hit = [x for x in calls if x[1] == "stop"]
        return dict(ended=len(hit) > 0, stops=[[at_kid(x[0]), *x[1:]] for x in hit], leaves=dict(played=U32(float(u.mem_read(SEED, 1)[0]))))
    return dict(f=dict(m_bFireOnEmissionEnd=flag(0.3), m_bIncludeChildren=flag(0.6)), kids=kids, emitter=dict(more=more, off=off), state=dict(played=done), before=before, after=after)


def emitter_answer(uc): uc.reg_write(UC_X86_REG_RAX, int(ANSWER["more"]))
hook_import(SCR + 0xd80 + 0x128, emitter_answer)


def child_points(c, w): return dict(kids=[dict(group=R.choice([3, 3, 0]), at=r3(50)) for _ in range(R.randint(0, 6))], f=dict(m_nChildGroupID=R.choice([3, 3, 0]), m_nChildControlPoint=R.choice([0, 1, 7, 63]), m_nNumControlPoints=R.choice([0, 1, 2, 9]), m_nFirstSourcePoint=R.choice([0, 0, 1, 2]), m_bSetOrientation=flag()))


def rigid(c, w):
    by = R.choice([-1, -1, 0, 1, 2, 3, -5])
    if by >= 0 and flag(): points_at(c, w, by, [between(-2, 3) for _ in range(3)])
    return dict(f=dict(m_nControlPointNumber=R.choice([cp(), cp(), cp(), 70, -1]), m_nScaleControlPoint=by, m_nScaleCPField=R.randint(-1, 3), m_nFieldInput=R.choice(VECS), m_nFieldOutput=R.choice(VECS), m_bOffsetLocal=flag(0.6)))


def sim_rate(c, w): return dict(f=dict(m_flSimulationScale=once(-1, 4)), after=lambda: dict(own=dict(simScale=floats_at(c.BASE + 0x8c4, 1)[0])))


def external_wind(c, w):
    v = R.choice([[0.0] * 3, r3(300)]); ANSWER.update(wind=v)
    def before(): u64(c.BASE + 0x1d8, QUERY)
    def after(): u64(c.BASE + 0x1d8, Q); return {}
    return dict(f=dict(m_nCP=cp(), m_nCPOutput=cp(), m_vecScale=vonce(3), m_bSetMagnitude=flag(), m_nOutVectorField=R.randint(0, 2)), query=dict(wind=v, gravity=[0.0] * 3, water=False, own=[0.0] * 3), before=before, after=after)


def hsl(c, w):
    n = w["n"]; x = lambda: R.choice([0.0, 1.0, unit(), unit(), unit()]); g = lambda: [x()] * 3
    rewrite(c, w, 6, [g() if flag(0.15) else [x(), x(), x()] for _ in range(n)], True)
    return dict(f=dict(m_flHueAdjust=R.choice([lit(0), fin(lo=-800, hi=800)]), m_flSaturationAdjust=fin(lo=-1, hi=1), m_flLightnessAdjust=fin(lo=-1, hi=1)))


def saved_path(c, w):
    n = w["n"]; rewrite(c, w, 15, [[unit(), float(R.randint(-1, 5)), float(R.randint(0, 3))] for _ in range(n)]); rewrite(c, w, 8, [F(w["time"] - R.choice([R.uniform(0, 2) * w["dt"], R.uniform(0, 5)])) for _ in range(n)])
    pairs = flag(); a, b = R.choice([(0, 3), (0, 3), (1, 3), (cp(), cp())]); m = max(1, b - a) if pairs else 1
    kept = [None if flag(0.3) else [r3(100) for _ in range(3)] for _ in range(m)]; p = dict(m_nStartControlPointNumber=a, m_nMidControlPointNumber=R.choice([-1, -1, cp()]), m_nEndControlPointNumber=b, m_nBulgeControl=R.randint(0, 2), m_flBulge=R.choice([0.0, between(-9, 9)]),
        m_flMidPoint=R.choice([0.5, unit()]), m_vStartPointOffset=r3(9), m_vMidPointOffset=r3(9), m_vEndOffset=r3(9))
    where = lambda i: [SEED + o + 12 * i for o in (0, 0x300, 0x600)]
    def before():
        for i, x in enumerate(kept): [put(at, v) for at, v in zip(where(i), x or [[HUGE] * 3] * 3)]
    def after(): out = [[floats_at(at, 3) for at in where(i)] for i in range(m)]; return dict(leaves=dict(saved=out))
    return dict(f=dict(m_bCPPairs=pairs, m_PathParams=p, m_flFadeStart=unit(), m_flFadeEnd=unit()), state=dict(saved=[x or [[HUGE] * 3] * 3 for x in kept]), before=before, after=after)


def inherit(c, w):
    m = R.choice([0, 1, 2, 5, 9, 14]); out = R.choice([*SCALAR, *VECS, 11, 14]); val = lambda: value(out) if out not in (6, 22, 21, 7, 16) else (between(-1, 2) if out in (7, 16) else [between(-1, 2) for _ in range(3)])
    cur = {out: [val() for _ in range(m)]}; parent_bank(m, cur); i = R.randint(0, 9)
    return dict(f=dict(m_flScale=R.choice([1.0, between(-1, 3)]), m_nFieldOutput=out, m_nIncrement=R.choice([1, 1, 2, 5, 0]), m_bRandomDistribution=flag(0.3)), parent=dict(count=m, cur=cur), state=dict(cursor=i),
                before=lambda: (u64(c.BASE + 0x28, PAR), i32(SEED, i)), after=lambda: dict(leaves=dict(cursor=U32(float(struct.unpack("<i", u.mem_read(SEED, 4))[0])))))


def cull(c, w):
    i = R.randint(0, 3); h = W.model(c, w, i, snapshots=0.5, now=0.6, ancestors=0.3); e = c.CPS + 0xe0 * i; n = w["n"]
    rewrite(c, w, 0, [r3(R.choice([15, 40, 90])) for _ in range(n)])
    if h["rec"]: h["rec"]["kind"] = R.choice([0, 0, 1, 2, 3]); i32(e + 0xc0, h["rec"]["kind"])
    if "up" not in h:
        h["own"] = flag(0.9)
        if h["own"]: u64(e + 0x60, c.BASE); u64(c.BASE, W.KEEP)
    return dict(f=dict(m_nControlPointNumber=i, m_bBoundBox=flag(0.4), m_bCullOutside=flag(), m_bUseBones=flag(0.4), m_HitboxSetName=W.SET()), hit=h, before=lambda: None)


# ---- a named value: what the collection's vf 0x450 is handed
HANDED, VARS, WIDE = [], MINE + 0x1000, dict(PVAL_FLOAT=1, PVAL_VEC3=3, PVAL_TRANSFORM=8)
def handed(uc):
    """A value of up to 8 bytes lies in it, a larger one behind its pointer (0x18039e830)."""
    v, n = uc.reg_read(UC_X86_REG_R8), WIDE[ANSWER["type"]]; HANDED.extend(floats_at(v if n == 1 else struct.unpack("<Q", uc.mem_read(v, 8))[0], n))
def variable(c, w):
    t = R.choice(["PVAL_FLOAT", "PVAL_VEC3", "PVAL_TRANSFORM", "PVAL_TRANSFORM", "PVAL_INT"]); name = R.choice(["speed", "speed", "speed", ""]); HANDED.clear(); ANSWER["type"] = t
    def before():
        u64(c.BASE, VARS); i32(OBJ + 0x1e8, len(name)); i32(OBJ + 0x220, dict(PVAL_FLOAT=2, PVAL_VEC3=5, PVAL_TRANSFORM=9, PVAL_INT=1)[t])
    return dict(f=dict(m_variableReference=dict(m_variableName=name, m_variableType=t), m_transformInput=tin(), m_positionOffset=R.choice([[0.0] * 3, r3(40)]), m_rotationOffset=R.choice([[0.0] * 3, r3(200)]), m_vecInput=vonce(20), m_floatInput=once()),
                before=before, after=lambda: dict(handed=list(HANDED)))


hook_import(VARS + 0x450, handed)
hook_import(0x1804673f8, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0))  # _MakeGlobalSymbolCaseSensitive: none of these types has a subtype
simple = lambda make: lambda c, w: dict(f=make())
SPECS = {
    "LerpVector": lerp_vector, "SetControlPointToWaterSurface": water, "NormalLock": normal_lock, "SetControlPointsToParticle": onto_points, "HSVShiftToCP": hsv, "PinParticleToCP": pin,
    "PercentageBetweenTransforms": percentage, "DecayClampCount": clamp_count, "RepeatedTriggerChildGroup": triggered, "CycleScalar": cycle,
    "RemapVisibilityScalar": simple(lambda: dict(m_nFieldInput=R.choice(SCALAR), m_nFieldOutput=R.choice(SCALAR), m_flRadiusScale=between(0, 3), **span("m_flInputMin", "m_flInputMax", -2, 3), **span("m_flOutputMin", "m_flOutputMax", -2, 3))),
    "SetControlPointFromObjectScale": object_scale,
    "OscillateScalarSimple": simple(lambda: dict(m_Rate=between(-9, 9), m_Frequency=between(-5, 5), m_nField=R.choice([*SCALAR, 0]), m_flOscMult=between(-3, 3), m_flOscAdd=between(-2, 2))),
    "RampScalarSpline": lambda c, w: dict(f=dict(random_window() if flag(0.8) else {}, m_nField=R.choice(SCALAR), m_RateMin=between(-9, 9), m_RateMax=between(-9, 9), m_flBias=R.choice([0.5, 0.0, 1.0, unit(), unit(), -0.3]), m_bEaseOut=flag())),
    "PlayEndCapWhenFinished": finished, "WindForce": simple(lambda: dict(m_vForce=r3(300))),
    "ClampVector": lambda c, w: dict(f=dict(m_nFieldOutput=R.choice(VECS), m_vecOutputMin=vin(9), m_vecOutputMax=vin(30))),
    "SetVariable": variable, "SetParentControlPointsToChildCP": child_points,
    "RampCPLinearRandom": simple(lambda: dict(m_nOutControlPointNumber=cp(), m_vecRateMin=r3(90), m_vecRateMax=r3(90))),
    "MovementRigidAttachToCP": rigid, "CPOffsetToPercentageBetweenCPs": offset_percentage, "SetSimulationRate": sim_rate, "RemapExternalWindToCP": external_wind, "ColorAdjustHSL": hsl,
    "RemapControlPointDirectionToVector": simple(lambda: dict(m_nFieldOutput=R.choice(VECS), m_flScale=between(-3, 3), m_nControlPointNumber=cp())),
    "LockToSavedSequentialPath": saved_path, "InheritFromParentParticles": inherit, "ModelCull": cull,
    "SetControlPointToHand": simple(lambda: dict(m_nCP1=cp(), m_nHand=R.randint(0, 1), m_vecCP1Pos=r3(9), m_bOrientToHand=flag())),
}

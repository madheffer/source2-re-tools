"""More fields for op2_emu.py, as op2_cases.py: the rarely used operators and forces (operators-rare.test.ts).

    python op2_emu.py <out.json> [rounds] [seed] "" rare_cases
"""
from op2_cases import *
from op2_cases import R, F, r3, unit, SPECS as _
from op4_cases import PAR, noting, on_collections, parent_bank

span = lambda a, b, lo=-300, hi=300: {a: between(lo, hi), b: between(lo, hi)} if R.random() < 0.9 else {a: 2.0, b: 2.0}
cp = lambda lo=0: R.randint(lo, 3)
part = lambda: R.randint(0, 2)


def flat(c, w):
    """Some particles right on the point."""
    if R.random() < 0.3: w["cps"][0][0] = [0.0, 0.0, 5.0]; put(c.CPS, [0.0, 0.0, 5.0])
    return dict(f=dict(m_flRotOffset=between(-200, 200), m_flSpinStrength=R.choice([1.0, unit()]), m_nCP=cp(), m_nFieldOutput=R.choice([4, 12, 20])))


def plane(c, w): return dict(f=dict(m_flMinDist=between(-50, 50), m_flMaxDist=R.choice([between(-100, 200), 0.0]), m_vecForceAtMinDist=r3(300), m_vecForceAtMaxDist=r3(300), m_vecPlaneNormal=R.choice([[0, 0, 1], r3(1)]),
                                 m_nControlPointNumber=cp(), m_flExponent=R.choice([1.0, 2.0, 0.5, 0.25, -1.0, 0.0, 300.0, 3.3])))


def remap_cp(c, w): return dict(f=dict(m_nInputControlPoint=cp(), m_nOutputControlPoint=cp(), m_nInputField=part(), m_nOutputField=part(), m_bDerivative=flag(), m_flInterpRate=R.choice([1.0, unit(), 0.0, 1.5, -0.5]),
                                    **span("m_flInputMin", "m_flInputMax"), **span("m_flOutputMin", "m_flOutputMax")))


def speed(c, w):
    k = dict(m_nInControlPointNumber=cp(), m_nOutControlPointNumber=cp(-1), m_nField=R.randint(-1, 2), m_bUseDeltaV=flag(), **span("m_flInputMin", "m_flInputMax", 0, 9000), **span("m_flOutputMin", "m_flOutputMax"))
    last = r3(3000)
    return dict(f=k, state=dict(last=last), before=lambda: put(SEED + 0, last))


def expression(c, w):
    a, b = once(), once()
    if flag(0.2): b = lit(R.choice([0.0, 2.0])); a = lit(R.choice([2.0, 7.0, -3.0]))
    return dict(f=dict(m_nExpression=R.choice([k for k, v in ENUMS["ScalarExpressionType_t"].items() if 0 <= v <= 10]), m_flInput1=a, m_flInput2=b, m_nOutputCP=cp(), m_nOutVectorField=part(),
                       m_flInterpolation=R.choice([lit(1), lit(unit()), once(0, 1)])))


def rotation(c, w): return dict(f=dict(m_vecRotAxis=R.choice([VLIT([0, 0, 1]), VLIT([0, 0, 0]), vonce(3)]), m_flRotRate=once(-400, 400), m_nCP=cp(), m_nLocalCP=cp(-1)))


METHODS = [k for k, v in ENUMS["ParticleSetMethod_t"].items() if 0 <= v <= 5]
SETS = [k for k, v in ENUMS["ParticleTraceSet_t"].items() if v >= 0]


def still(c, w):
    """Some particles that have not moved."""
    for p in range(w["n"]):
        if R.random() < 0.2: w["cur"][2][p] = list(w["cur"][0][p])
    c.next = AREA + 2 * STEP; c.attr(47, 3, w["cur"][2])


def tracers(c, w):
    """Some lives that end in this step."""
    t = w["time"]
    for p in range(w["n"]):
        if R.random() < 0.4: w["cur"][1][p] = F(max(0.0, t - w["cur"][8][p] - R.uniform(-0.2, 1.4) * w["dt"]))
    c.next = AREA + STEP; c.attr(47, 1, w["cur"][1]); a, b = window(0, 0.6); d, e = window(0.4, 1.2)
    return dict(f=dict(m_flStartFadeInTime=a, m_flEndFadeInTime=R.choice([b, b, F(a * 0.5)]), m_flStartFadeOutTime=d, m_flEndFadeOutTime=e, m_flStartAlpha=between(0, 1.5), m_flEndAlpha=between(0, 1)))


def matching(c, w):
    still(c, w); mean = R.choice([[0.0] * 4, [*r3(1), between(0, 300)]]); near = R.choice([-1.0, -1.0, 0.0, between(20, 200), 400.0])
    k = dict(m_flDirScale=unit(), m_flSpdScale=unit(), m_flNeighborDistance=near, m_flFacingStrength=R.choice([1.0, 0.0, unit(), 1.5]), m_nCPBroadcast=R.choice([-1, -1, 0, 2]))
    if R.random() < 0.15 and near < 0:  # straight up: the axes' special case
        for p in range(w["n"]): x = w["cur"][0][p]; w["cur"][2][p] = [x[0], x[1], F(x[2] - 3)]
        c.next = AREA + 2 * STEP; c.attr(47, 3, w["cur"][2])
    return dict(f=k, state=dict(mean=mean), before=lambda: put(SEED + 0, mean), after=lambda: dict(mean=list(struct.unpack("<4I", u.mem_read(SEED, 16)))))


def between_transforms(c, w):
    return dict(f=dict(m_nFieldOutput=R.choice(SCALAR), m_TransformStart=tin(), m_TransformEnd=tin(), m_flInputMin=fin((0, 0, 2, 21), 0, 200), m_flInputMax=R.choice([lit(128), fin((0, 2, 21), 0, 500)]), m_flOutputMin=fin(), m_flOutputMax=fin(),
                       m_flMaxTraceLength=R.choice([-1.0, between(1, 300)]), m_flLOSScale=between(0, 2), m_nTraceSet=R.choice(SETS), m_bLOS=flag(), m_nSetMethod=R.choice(METHODS)), frac=R.choice([1.0, unit()]))


def direction(c, w): return dict(f=dict(m_nCP=cp(), m_nFieldOutput=R.choice([0, 2, 17, 21, 22]), m_flScale=between(-3, 3), m_flOffsetRot=R.choice([0.0, between(-200, 200)]), m_vecOffsetAxis=R.choice([[0, 0, 0], [0, 0, 1], r3(2)]), m_bNormalize=flag(),
                                  m_nFieldStrength=R.choice([19, 19, 3, 7, 16])))


def velocity(c, w): still(c, w); return dict(f=dict(m_nFieldOutput=R.choice([0, 2, 17, 21, 22, 6]), m_flScale=between(-3, 3), m_bNormalize=flag()))


# what Hammer's query answers: vf 0x210 (in view) no, 0xd0 (how much is seen) all, 0x88 / 0x98 the origin unturned
hook_import(Q + 0x10 + 0x210, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0))
hook_import(Q + 0x10 + 0xd0, lambda uc: set_xmm_f(0, 1.0))
hook_import(Q + 0x10 + 0x88, lambda uc: (put(uc.reg_read(UC_X86_REG_RDX), [0.0] * 3), uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RDX))))
hook_import(Q + 0x10 + 0x98, lambda uc: (put(uc.reg_read(UC_X86_REG_RDX), [0.0] * 7 + [1.0]), uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RDX))))
VECS, OPS = [0, 2, 17, 21, 22, 6], lambda e: [k for k, v in ENUMS[e].items() if 0 <= v <= 8]


def looped(c, w):
    """A point that moves a little or a lot."""
    i = cp()
    if flag(0.6): p = [F(x + R.uniform(-2, 2)) for x in w["cps"][i][0]]; w["cps"][i][7] = p; put(c.CPS + 0xe0 * i + 0xc, p)
    return dict(f=dict(m_nCP=i, m_flDistance=R.choice([lit(200), once(20, 400)]), m_vecScale=R.choice([VLIT([1, 1, 1]), vonce(2)]), m_nDistSqrAttr=R.choice([19, 19, 3, 7])))


def offscreen(c, w): seen = F(w["time"] - R.uniform(0, 5)); return dict(f=dict(m_flOffscreenTime=R.choice([lit(2), once(0, 4)])), state=dict(seen=seen), before=lambda: u.mem_write(SEED, struct.pack("<d", seen)))


# the scalar noise's tables (0x180366430), the query's gravity (vf 0x268) and impulses (vf 0x200), the definition's limit (vf 0xc8)
for a in (0x18000d1b0, 0x1800090d0, 0x180002ca0, 0x18000d2d0, 0x18000d2f0, 0x18000d310, 0x18000d330, 0x18000d350, 0x18000d370, 0x18000d3f0): call(a)
host = dict(gravity=[0.0, 0.0, -800.0], maxParticles=1000, impulses=[])
DVT, SNAP, PUSH = HEAP + 0xe0_0000, HEAP + 0xe1_0000, HEAP + 0xe2_0000


def answer_gravity(uc):
    at = struct.unpack("<Q", uc.mem_read(uc.reg_read(UC_X86_REG_RSP) + 0x30, 8))[0]; put(at, sum(([x] * 4 for x in host["gravity"]), []) * max(1, uc.reg_read(UC_X86_REG_R9) & 0xff)); uc.reg_write(UC_X86_REG_RAX, 1)


def answer_impulses(uc):
    at, m = uc.reg_read(UC_X86_REG_RDX), 0
    for i, x in enumerate(host["impulses"]):
        e = PUSH + 0x30 * i; put(e, [0, x["radius"], x["strength"], x["exponent"], *x["at"]]); i32(e + 0x28, x["type"], x["falloff"]); m |= x["type"]
    i32(at, len(host["impulses"])); u64(at + 8, PUSH); uc.reg_write(UC_X86_REG_RAX, m)


hook_import(Q + 0x10 + 0x268, answer_gravity)
hook_import(Q + 0x10 + 0x200, answer_impulses)
hook_import(DVT + 0xc8, lambda uc: uc.reg_write(UC_X86_REG_RAX, host["maxParticles"]))


def answer_hits(uc):
    """The trace answers the case's hits in turn: the fraction, the end (+0x84) and the normal (+0x90)."""
    if not host.get("hits"): return answer_trace(uc)
    h = host["hits"][host["hit"] % len(host["hits"])]; host["hit"] += 1; st = struct.unpack("<9Q", uc.mem_read(uc.reg_read(UC_X86_REG_RSP), 72))
    s, e = (struct.unpack("<3f", uc.mem_read(uc.reg_read(r), 12)) for r in (UC_X86_REG_RDX, UC_X86_REG_R8)); traced.extend(U32(x) for x in (*s, *e))
    put(st[8] + 0x84, [e[i] if h["frac"] == 1 else F(F(F(e[i] - s[i]) * h["frac"]) + s[i]) for i in range(3)]); put(st[8] + 0x90, h["n"]); put(st[8] + 0xac, [h["frac"]])


hook_import(Q + 0x10 + 0x20, answer_hits)
hook_import(Q + 0x10 + 0xa0, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0))


def empty_answer(uc, *a):
    """0x18037eb60, the answer a trace starts from: nothing hit."""
    at = uc.reg_read(UC_X86_REG_RCX); uc.mem_write(at, bytes(0xc0)); put(at + 0xac, [1.0])


u.hook_add(UC_HOOK_CODE, empty_answer, begin=0x18037eb60, end=0x18037eb60)


def hits(k, all_=0.0):
    host["hits"] = [dict(frac=1.0 if R.random() < 0.35 else unit(), n=unit_vec()) for _ in range(5)]; host["hit"] = 0
    k["host"] = dict(hits=host["hits"]); k["frac"] = 1.0; done = k.get("after"); k["after"] = lambda: (host.pop("hits"), done() if done else {})[1]
    return k


def unit_vec():
    v = R.choice([[0.0, 0.0, 1.0], r3(1)]); l = math.sqrt(sum(x * x for x in v)) or 1.0
    return [F(x / l) for x in v]


def start_bank(a, n):
    """A vector attribute's starting values, as they are now."""
    raw = get(AREA + (49 + a) * STEP, ((n + 3) // 4) * 12)
    return [[raw[(p // 4) * 12 + k * 4 + p % 4] for k in range(3)] for p in range(n)]


def place(c, w):
    t, n = w["time"], w["n"]; since = F(t - R.uniform(0, 3)); cps = w["cps"]; near = lambda i: [F(x + R.uniform(-30, 30)) for x in cps[i][0]]
    refs, lerp = [[3.4028234663852886e38] * 3 for _ in range(2)], [3.4028234663852886e38] * 3; k = dict(m_flTolerance=R.choice([32.0, 32.0, between(5, 60), 0.0]), m_flLerpRate=R.choice([0.0, 0.0, between(0.1, 4), -1.0]))
    for q, i in (("m_nRefCP1", 0), ("m_nRefCP2", 1), ("m_nLerpCP", 2)):
        if flag(0.4):
            k[q] = j = cp()
            if flag(0.8): p = near(j); refs[i:i + 1] = [p] if i < 2 else []; lerp = p if i == 2 else lerp
    if flag(0.3):
        for p in range(n):
            if flag(): w["cur"][15][p] = [0.0, 0.0, 0.0]
        c.next = AREA + 15 * STEP; c.attr(47, 3, w["cur"][15])
    if flag(0.3):
        for p in range(n):
            if flag(0.7): w["init"][15][p] = [0.0, *w["init"][15][p][1:]]
        c.next = AREA + (49 + 15) * STEP; c.attr(47, 3, w["init"][15])
    got = lambda at: list(struct.unpack("<3I", u.mem_read(at, 12)))
    return hits(dict(f=dict(m_flOffset=fin(), m_flMaxTraceLength=R.choice([128.0, between(1, 200)]), m_vecTraceDir=R.choice([VLIT([0, 0, -1]), VLIT([0, 0, -1]), vin(1)]), m_flTraceOffset=R.choice([64.0, between(-5, 90)]),
                            m_nTraceMissBehavior=R.randint(0, 2), m_nTraceSet=R.choice(SETS), m_bIncludeShotHull=flag(), m_bIncludeWater=flag(), m_bSetNormal=flag(), m_bScaleOffset=flag(0.3), m_nPreserveOffsetCP=R.choice([-1, -1, cp()]), **k),
                     state=dict(refs=refs, lerp=lerp, since=since), before=lambda: (put(SEED, [*refs[0], *refs[1], *lerp, since]), i32(SEED + 0x28, 0)),
                     after=lambda: dict(leaves=dict(refs=[got(SEED), got(SEED + 12)], lerp=got(SEED + 24), since=got(SEED + 36)[0]), starts={a: start_bank(a, n) for a in (2, 15)})))


def impact(c, w):
    nxt = R.choice([-1.0, F(w["time"] - 1), F(w["time"] + 1), w["time"]]); w["prevAxes"] = None
    return hits(dict(f=dict(m_nCPOut=cp(), m_nCPIn=cp(), m_flUpdateRate=R.choice([0.5, -1.0, 0.0, between(0, 4)]), m_flTraceLength=R.choice([lit(1024), once(0, 300)]), m_flStartOffset=R.choice([0.0, between(-20, 20)]), m_flOffset=R.choice([0.0, between(-20, 20)]),
                            m_vecTraceDir=R.choice([[0, 0, 0], [0, 0, -1], r3(2)]), m_nTraceSet=R.choice(SETS), m_bSetToEndpoint=flag(0.4), m_bTraceToClosestSurface=flag(0.4), m_bIncludeWater=flag()),
                     state=dict(next=nxt), before=lambda: put(SEED + 4, [nxt]), after=lambda: dict(leaves=dict(next=struct.unpack("<I", u.mem_read(SEED + 4, 4))[0]))))


def nearest(c, w):
    """The parent's particles, some of this system's own on top of one another."""
    n, m, k = w["n"], R.choice([0, 1, 2, 4, 6]), R.randint(1, 5); X = w["cur"][0]
    for p in range(n):
        if flag(0.2): X[p] = list(X[R.randrange(n)])
        if flag(0.1): w["cur"][2][p] = list(X[p])
    for a in (0, 2): c.next = AREA + a * STEP; c.attr(47, 3, w["cur"][a])
    cur = {0: [list(R.choice(X)) if n and flag(0.2) else r3(100) for _ in range(m)], 3: [between(0, 30) for _ in range(m)]}; parent_bank(m, cur)
    return dict(f=dict(m_nFirstControlPoint=cp(), m_nSecondControlPoint=cp(), m_bUseRadius=flag(0.6), m_flRadiusScale=once(0, 3), m_flParentRadiusScale=once(0, 3)), before=lambda: u64(c.BASE + 0x28, PAR),
                parent=dict(count=m, cur=cur), kids=[dict(group=0, at=r3(50)) for _ in range(k)])


PATHS = HEAP + 0xd0_0000
def sequential(c, w):
    n = w["n"]; w["cur"][15] = [[unit(), float(R.randint(0, 3)), float(R.randint(0, 3))] for _ in range(n)]; w["cur"][8] = [F(w["time"] - R.choice([R.uniform(0, 2) * w["dt"], R.uniform(0, 5)])) for _ in range(n)]
    for a, d in ((15, 3), (8, 1)): c.next = AREA + a * STEP; c.attr(47, d, w["cur"][a])
    old = [[i, [r3(100) for _ in range(3)]] for i in sorted(R.sample(range(4), R.randint(0, 4)))]
    def before():
        for q, (i, p) in enumerate(old): i32(PATHS + 0x2c * q, i, 0); put(PATHS + 0x2c * q + 8, sum(p, []))
        i32(SEED, len(old), 0); u64(SEED + 8, PATHS); i32(SEED + 16, 64, 0)
    def after():
        k = struct.unpack("<i", u.mem_read(SEED, 4))[0]; at = struct.unpack("<Q", u.mem_read(SEED + 8, 8))[0]; out = []
        for q in range(k): x = struct.unpack("<ii9I", u.mem_read(at + 0x2c * q, 0x2c)); out.append([U32(float(x[0])), list(x[2:])])
        return dict(leaves=dict(paths=out))
    return dict(f=dict(m_bCPPairs=flag(), m_PathParams=dict(m_nStartControlPointNumber=R.choice([0, cp()]), m_nMidControlPointNumber=R.choice([-1, -1, cp()]), m_nEndControlPointNumber=R.choice([3, cp()]), m_nBulgeControl=R.randint(0, 2), m_flBulge=R.choice([0.0, between(-9, 9), between(-1, 1)]),
                                                               m_flMidPoint=R.choice([0.5, unit()]), m_vStartPointOffset=r3(9), m_vMidPointOffset=r3(9), m_vEndOffset=r3(9))), state=dict(paths=old), before=before, after=after)


def select(w):
    begun, size, was, since = flag(0.8), R.randint(0, 5), R.randint(0, 3), R.choice([0, 0, 1, 2]); same = flag(0.2)
    count = lambda lo, hi: R.choice([lit(R.randint(lo, hi)), once(lo, hi)])
    return (dict(m_nChildGroupID=R.choice([lit(3), lit(3), lit(0)]), m_nFirstChild=lit(since) if same else count(0, 3), m_nNumChildrenToEnable=lit(was) if same else count(-1, 6), m_bPlayEndcapOnStop=flag(), m_bDestroyImmediately=flag(0.4)),
            lambda: (byte(SEED, int(begun)), i32(SEED + 4, was, since, size)), dict(selected={"begun": begun, "running": was, "from": since, "size": size}), False)


noting(0x18004c720, lambda b, uc: (b, "start", uc.reg_read(UC_X86_REG_RDX) & 0xff))


def gravity(c, w):
    host["gravity"] = g = R.choice([[0.0, 0.0, -800.0], [0.0, 0.0, 0.0], r3(900), [0.0, 0.0, 300.0]])
    return dict(f=dict(m_nCPInput=cp(), m_nCPOutput=cp(), m_flScale=R.choice([lit(1), once(-2, 2)]), m_bSetPosition=flag(0.8), m_bSetOrientation=flag(0.8), m_bSetZDown=flag()), host=dict(gravity=g))


def impulse(c, w):
    X = w["cur"][0]; near = lambda: [F(x + R.uniform(-60, 60)) for x in R.choice(X)]
    host["impulses"] = L = [dict(radius=between(5, 300), strength=between(-900, 900), exponent=R.choice([0.5, 1.0, 2.0, between(0, 30), 0.0, -1.0]), at=R.choice([near(), near(), list(X[0])]), type=R.choice([2, 4, 16]),
                                 falloff=R.randint(0, 3)) for _ in range(R.randint(1, 4))]
    return dict(f=dict(m_flForceScale=fin(), m_bRopes=flag(0.8), m_bRopesZOnly=flag(), m_bExplosions=flag(0.8), m_bParticles=flag(0.8)), host=dict(impulses=L))


def maintain(c, w):
    n = w["n"]; t = w["time"]; delay = R.choice([0.0, 0.0, 1.0, between(0, 3)]); marked = R.choice([0, 0, 1, 2]) if delay else 0; h = dict(maxParticles=R.choice([1000, 1000, max(1, n - 2)]))
    host.update(h); u64(DEF, DVT); life = [F(R.choice([R.uniform(0, 9), R.uniform(0, 9), 0.0, -R.uniform(0, 9)])) for _ in range(n)]
    w["cur"][1] = life; c.next = AREA + STEP; c.attr(47, 1, w["cur"][1])
    k = dict(m_nParticlesToMaintain=R.randint(0, n + 3), m_flDecayDelay=delay, m_bLifespanDecay=flag(), m_flScale=R.choice([lit(1), once(0, 2)]), m_bKillNewest=flag())
    if flag(0.25): i = cp(); k["m_nSnapshotControlPoint"] = i; h["snapshot"] = dict(cp=i, count=R.randint(0, n)); u64(c.CPS + 0xe0 * i + 0x78, SNAP); u64(SNAP, SNAP + 0x100); i32(SNAP + 0x100 + 0x9e0, h["snapshot"]["count"])

    def after():
        for i in range(4): u64(c.CPS + 0xe0 * i + 0x78, 0)
        return dict(leaves=dict(marked=U32(float(u.mem_read(SEED, 4)[0]))))
    return dict(f=k, host=h, state=dict(marked=marked), before=lambda: i32(SEED, marked), after=after)


def remapped():
    """An output remap: only its map is read."""
    t = R.choice([1, 2, 2, 5, 6, 7, 8, 9]); k = {q: between(-3, 3) for q in ("m_flMultFactor", "m_flInput0", "m_flInput1", "m_flOutput0", "m_flOutput1", "m_flNotchedRangeMin", "m_flNotchedRangeMax", "m_flNotchedOutputOutside", "m_flNotchedOutputInside")}
    return dict(m_nType=0, m_nMapType=t, m_nInputMode=R.randint(0, 1), m_nRoundType=R.randint(0, 2), m_flCompareValue=R.choice([2.0, between(-2, 2)]), **k)


FLOATS = lambda: OPS("VectorFloatExpressionType_t")
REMAPS = lambda: R.choice([{}, {}, dict(m_flOutputRemap=remapped())])
SPECS = {
    "SelectivelyEnableChildren": on_collections(select),
    "ConnectParentParticleToNearest": nearest, "LockToSavedSequentialPathV2": sequential,
    "MovementPlaceOnGround": place, "SetControlPointToImpactPoint": impact,
    "ExternalGameImpulseForce": impulse, "SetGravityToCP": gravity, "DecayMaintainCount": maintain,
    "ColorInterpolateRandom": lambda c, w: dict(f=dict(m_ColorFadeMin=[R.randint(0, 255) for _ in range(3)], m_ColorFadeMax=[R.randint(0, 255) for _ in range(3)], m_flFadeStartTime=R.choice([0.0, unit()]), m_flFadeEndTime=R.choice([1.0, unit(), 0.0]),
                                                       m_nFieldOutput=R.choice([6, 6, 22, 0]), m_bEaseInOut=flag())),
    "DistanceBetweenVecs": lambda c, w: dict(f=dict(m_nFieldOutput=R.choice(SCALAR), m_vecPoint1=vin(), m_vecPoint2=vin(), m_flInputMin=fin((0, 0, 2, 21), 0, 200), m_flInputMax=R.choice([lit(128), fin((0, 2, 21), 0, 500)]), m_flOutputMin=fin(), m_flOutputMax=fin(),
                                                    m_nSetMethod=R.choice(METHODS), m_bDeltaTime=flag(0.3))),
    "SetFloatAttributeToVectorExpression": lambda c, w: dict(f=dict(m_nExpression=R.choice(FLOATS()), m_vInput1=vin(), m_vInput2=vin(), m_nOutputField=R.choice(SCALAR), m_nSetMethod=R.choice(METHODS), **REMAPS())),
    "SetVectorAttributeToVectorExpression": lambda c, w: dict(f=dict(m_nExpression=R.choice(OPS("VectorExpressionType_t")), m_vInput1=vin(), m_vInput2=vin(), m_flLerp=fin(), m_nOutputField=R.choice(VECS), m_nSetMethod=R.choice(METHODS), m_bNormalizedOutput=flag(0.3))),
    "SetControlPointFieldFromVectorExpression": lambda c, w: dict(f=dict(m_nExpression=R.choice(FLOATS()), m_vecInput1=vonce(), m_vecInput2=vonce(), m_nOutputCP=cp(), m_nOutVectorField=part(), **REMAPS())),
    "OscillateVectorSimple": lambda c, w: dict(f=dict(m_Rate=r3(90), m_Frequency=r3(5), m_nField=R.choice(VECS), m_flOscMult=between(-3, 3), m_flOscAdd=between(-2, 2), m_bOffset=flag())),
    "RemapCrossProductOfTwoVectorsToVector": lambda c, w: dict(f=dict(m_InputVec1=vin(), m_InputVec2=vin(), m_nFieldOutput=R.choice(VECS), m_bNormalize=flag())),
    "DifferencePreviousParticle": lambda c, w: dict(f=dict(m_nFieldInput=R.choice(VECS), m_nFieldOutput=R.choice(SCALAR), m_nSetMethod=R.choice(METHODS), m_bActiveRange=flag(), m_bSetPreviousParticle=flag(), **span("m_flInputMin", "m_flInputMax", 0, 150), **span("m_flOutputMin", "m_flOutputMax", -2, 3))),
    "RemapTransformVisibilityToScalar": lambda c, w: dict(f=dict(m_TransformInput=tin(), m_nFieldOutput=R.choice(SCALAR), m_nSetMethod=R.choice(METHODS), m_flRadius=between(0, 9), **span("m_flInputMin", "m_flInputMax", -2, 3), **span("m_flOutputMin", "m_flOutputMax", -2, 3))),
    "MovementLoopInsideSphere": looped, "DecayOffscreen": offscreen,
    "ControlPointToRadialScreenSpace": lambda c, w: dict(f=dict(m_nCPIn=cp(), m_vecCP1Pos=r3(9), m_nCPOut=cp(), m_nCPOutField=R.randint(-1, 2), m_nCPSSPosOut=cp())),
    "SetControlPointToVectorExpression": lambda c, w: dict(f=dict(m_nExpression=R.choice(OPS("VectorExpressionType_t")), m_nOutputCP=cp(), m_vInput1=vonce(), m_vInput2=vonce(), m_flLerp=fin(), m_bNormalizedOutput=flag())),
    "FadeAndKillForTracers": tracers, "VelocityMatchingForce": matching, "DistanceBetweenTransforms": between_transforms, "RemapDirectionToCPToVector": direction, "RemapVelocityToVector": velocity,
    "RemapScalar": lambda c, w: dict(f=dict(m_nFieldInput=R.choice(SCALAR), m_nFieldOutput=R.choice(SCALAR), m_bOldCode=flag(0.3), **span("m_flInputMin", "m_flInputMax", -2, 6), **span("m_flOutputMin", "m_flOutputMax", -2, 3))),
    "Orient2DRelToCP": flat, "ForceBasedOnDistanceToPlane": plane, "RemapCPtoCP": remap_cp, "RemapSpeedtoCP": speed, "SetControlPointFieldToScalarExpression": expression, "SetControlPointRotation": rotation,
    "RemapTransformOrientationToYaw": lambda c, w: dict(f=dict(m_TransformInput=tin(), m_nFieldOutput=R.choice([4, 12, 20]), m_flRotOffset=between(-200, 200), m_flSpinStrength=R.choice([1.0, unit()]))),
    "SetToCP": lambda c, w: dict(f=dict(m_nControlPointNumber=R.choice([-1, 0, 1, 2, 3]), m_vecOffset=r3(90), m_bOffsetLocal=flag())),
    "RemapCPVelocityToVector": lambda c, w: dict(f=dict(m_nControlPoint=cp(), m_nFieldOutput=R.choice([0, 2, 21, 6]), m_flScale=between(-3, 3), m_bNormalize=flag())),
    "LockPoints": lambda c, w: dict(f=dict(m_nMinCol=R.randint(-2, 6), m_nMaxCol=R.randint(-1, 30), m_nControlPoint=cp(), m_flBlendValue=unit())),
    "MovementMaintainOffset": lambda c, w: dict(f=dict(m_vecOffset=r3(40), m_nCP=cp(-1), m_bRadiusScale=flag())),
    "CPVelocityForce": lambda c, w: dict(f=dict(m_nControlPointNumber=cp(), m_flScale=fin())),
}

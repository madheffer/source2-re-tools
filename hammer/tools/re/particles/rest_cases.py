"""More fields for op2_emu.py, as op2_cases.py: the operators and pre-emission operators that no map seen so far uses
(operators-rest.vectors.json).

    python op2_emu.py <out.json> [rounds] [seed] "" rest_cases
"""
from fields_e_emu import NORMALS, NAMED
from workshop_cases import *
from workshop_cases import R, F, r3, unit
import hitbox_world as W
from attr_emu import light as shine

METHOD = lambda: R.choice(METHODS)
RANGES = lambda lo=-3, hi=3, a=-3, b=9: {**span("m_flInputMin", "m_flInputMax", lo, hi), **span("m_flOutputMin", "m_flOutputMax", a, b)}
FLAG = lambda at: U32(float(u.mem_read(at, 1)[0]))
VEC_OUT = [*VECS, *VECS, 10, 18]  # a vector into a scalar field spills into the next blocks; not into one the inputs read as they go (3, 7)


def once_in_endcap(c, w, f):
    """In the endcap or not, with the flag of an earlier run."""
    on, done = flag(0.85), flag(0.15)
    def before(): byte(c.BASE + 0x8c1, 0x40 if on else 0); byte(SEED, int(done))
    def after(): x = FLAG(SEED); byte(c.BASE + 0x8c1, 0); return dict(leaves=dict(done=x))
    return dict(f=f, endcap=dict(on=on, since=0.0), state=dict(done=done), before=before, after=after)


def timed(c, w):
    lead = flag(); t, dt = w["time"], w["dt"]; at = R.choice([unit(), F(t - 0.01), F(t + 0.5), t, 0.0]); done = flag(0.15)
    if lead:  # some pass that part of their life in this step
        at = unit(); rewrite(c, w, 1, [F(max(0.0, (t - b - R.uniform(-0.3, 1.5) * dt) / max(at, 0.01))) if flag(0.6) else l for b, l in zip(w["cur"][8], w["cur"][1])])
    return dict(f=dict(m_bProportional=lead, m_nFieldInput=R.choice(SCALAR), m_nFieldOutput=R.choice([*SCALAR, 9]), m_flRemapTime=at, **RANGES()), state=dict(done=done), before=lambda: byte(SEED, int(done)), after=lambda: dict(leaves=dict(done=FLAG(SEED))))


def lerp_end(c, w):
    on, t, n = flag(0.9), w["time"], w["n"]; start = R.choice([-HUGE, F(t - R.uniform(0, 2))]); out = R.choice(VECS)
    def before(): byte(c.BASE + 0x8c1, 0x40 if on else 0); put(SEED, [start])
    def after(): byte(c.BASE + 0x8c1, 0); return dict(leaves=dict(start=floats_at(SEED, 1)[0]), starts={out: start_bank(out, n)})
    return dict(f=dict(m_nFieldOutput=out, m_vecOutput=r3(20), m_flLerpTime=R.choice([1.0, 0.0, between(0, 5)])), endcap=dict(on=on, since=0.0), state=dict(start=start), before=before, after=after)


def light(c, w):
    v = R.choice([[255, 255, 255], [0, 0, 0], [R.randint(0, 255) for _ in range(3)]]); shine[0] = v
    rewrite(c, w, 6, [[between(-0.5, 1.5) for _ in range(3)] for _ in range(w["n"])])
    return dict(f=dict(m_flScale=R.choice([0.0, 1.0, between(-1, 2)]), m_bClampLowerRange=flag(), m_bClampUpperRange=flag()), host=dict(lightColor=v))


def to_initial(c, w):
    n = w["n"]; a = R.choice([15, 15, 17, 21, 0, 2]); rewrite(c, w, a, [list(x) if flag() else y for x, y in zip(w["init"][a], w["cur"][a])])
    return dict(f=dict(m_nControlPointNumber=R.choice([cp(), cp(), cp(), 70, -1]), m_flInterpolation=RATIO(), m_nCacheField=a, m_flScale=R.choice([lit(1), once(0, 3)]), m_vecScale=R.choice([VLIT([1, 1, 1]), vonce(3)])))


def rotations(c, w): return dict(f=dict(m_vecInput=R.choice([VLIT([1, 0, 0]), VLIT([0, 0, R.choice([1, -1])]), VLIT([0, 0, 0]), vin(3), vin(3)]), m_vecRotation=R.choice([VLIT([0, 0, 0]), vin(200)])))


def gravity(c, w):
    host["gravity"] = g = R.choice([[0.0, 0.0, -800.0], [0.0] * 3, r3(900)]); return dict(f=dict(m_vInput1=vin(60), m_nOutputField=R.choice(VEC_OUT), m_nSetMethod=METHOD(), m_bNormalizedOutput=flag()), host=dict(gravity=g))


def chladni(c, w):
    waves = R.choice([VLIT([64, 64, 64]), VLIT([R.choice([0.0, 8.0]), 9.0, R.choice([0.0, 30.0])]), vin(90)])
    return dict(f=dict(m_nFieldOutput=R.choice([*SCALAR, 4, 12, 20, 5]), m_flInputMin=fin(lo=-3, hi=0), m_flInputMax=R.choice([lit(2), fin(lo=0, hi=3)]), m_flOutputMin=fin(), m_flOutputMax=fin(), m_vecWaveLength=waves, m_vecHarmonics=R.choice([VLIT([2, 3, 0]), vin(5)]),
                       m_nSetMethod=METHOD(), m_nLocalSpaceControlPoint=R.choice([-1, cp()]), m_b3D=flag()))


def neighbour(c, w):
    n = w["n"]; rewrite(c, w, 0, [r3(R.choice([10, 60])) for _ in range(n)]); same = R.choice([(VECS, VECS), (SCALAR, SCALAR), (SCALAR, SCALAR), ([11, 14, 33, 44], [11, 14, 33, 44])])
    return dict(f=dict(m_nFieldInput=R.choice(same[0]), m_nFieldOutput=R.choice(same[1]), m_nIncrement=R.choice([1, 1, -1, 2, 0, R.randint(-20, 20)]), m_DistanceCheck=R.choice([lit(0), lit(40), fin(lo=0, hi=90)]), m_flInterpolation=RATIO()))


def peers(c, w):
    """The parent's children: this system somewhere among them."""
    k, me = R.randint(1, 4), 0; me = R.randrange(k); a, b = R.choice([(0, 0), (6, 6), (2, 21), (3, 3), (7, 7), (16, 3), (3, 7), (11, 11), (33, 14)]); peers, at = [], []
    for i in range(k):
        x = dict(group=R.choice([0, 0, 3]), count=R.choice([0, 1, 2, 3, 7])); x["vals"] = [value(a) if a not in (3, 7, 6) else ([between(-1, 2) for _ in range(3)] if a == 6 else between(-1, 2)) for _ in range(x["count"])]; peers.append(x); at.append(c.BASE if i == me else KIDS + i * 0x6000)
    old = R.choice([-1, -1, R.randrange(k)]); index = R.randint(0, 3) if old >= 0 and old != me else 0; old = -1 if old == me else old
    def before():
        u64(c.BASE + 0x28, PAR); u64(PAR + 0x20, at[0]); i32(DEF + 0x260, peers[me]["group"])
        for i, x in enumerate(peers):
            b_ = at[i]; u64(b_ + 0x30, at[i + 1] if i + 1 < k else 0)
            if i == me: continue
            u.mem_write(b_, bytes(0x2100)); u64(b_ + 0x30, at[i + 1] if i + 1 < k else 0); d = b_ + 0x5000; u64(b_ + 0x18, d); u64(d, d + 0x10); i32(d + 0x10 + 0x260, x["group"]); i32(b_ + 0x74, x["count"]); u64(b_ + 0x2d8 + 8 * a, b_ + 0x2000); byte(b_ + 0x460 + a, 12 if a in VEC else 4)
            for p, v in enumerate(x["vals"]):
                for l, y in enumerate(v if a in VEC else [v]): (i32 if a in INT else lambda q, z: put(q, [z]))(b_ + 0x2000 + 4 * ((p // 4) * (12 if a in VEC else 4) + p % 4 + 4 * l), y)
        u64(SEED, at[old] if old >= 0 else 0); i32(SEED + 8, index)
    def after():
        p, i = struct.unpack("<Qi", u.mem_read(SEED, 12)); u64(c.BASE + 0x30, 0); i32(DEF + 0x260, 0); return dict(peer=[at.index(p) if p else -1, i])
    return dict(f=dict(m_nFieldInput=a, m_nFieldOutput=b, m_nGroupID=R.choice([0, 0, 3])), peers=dict(me=me, field=a, old=old, index=index, list=peers), before=before, after=after)


def pin_rope(c, w):
    n, m = w["n"], R.choice([0, 1, 2, 3, 5]); ids = [R.randint(1, 6) for _ in range(m)]; many = R.randint(1, 4)
    rewrite(c, w, 47, [R.randint(1, 6) for _ in range(n)]); rewrite(c, w, 48, [[float(R.randint(0, many)), between(0, 9), float(many)] for _ in range(n)]); cur = {0: [r3(100) for _ in range(m)], 11: ids}; parent_bank(m, cur)
    return dict(f=dict(m_nParticleSelection=R.randint(0, 2), m_nParticleNumber=R.choice([lit(1), lit(2.7), once(-1, 4)])), parent=dict(count=m, cur=cur), before=lambda: u64(c.BASE + 0x28, PAR))


libm(0x180467290, "V_roundf")
# tier0 CVariableBitStringBase::Resize (0x180050160): bits, words, one word of its own, their pointer; what is new is 0
def resize(uc):
    s, n = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX) & 0xffffffff; was = struct.unpack("<i", uc.mem_read(s, 4))[0]; at = struct.unpack("<Q", uc.mem_read(s + 0x10, 8))[0]
    kept = int.from_bytes(uc.mem_read(at, (was + 31) // 32 * 4), "little") & ((1 << min(was, n)) - 1) if at and was > 0 else 0
    uc.mem_write(BITS, (kept & ((1 << 0x8000) - 1)).to_bytes(0x1000, "little")); i32(s, n, (n + 31) // 32); u64(s + 0x10, BITS if n else 0)
# g_pMemAlloc's Alloc, Realloc and GetSize, for the table of values
sizes, ptr = {}, lambda at: struct.unpack("<Q", u.mem_read(at, 8))[0]
def take(uc, size, old=0):
    at = H.heap[0]; H.heap[0] += (size + 0x1f) & ~0xf; sizes[at] = size; uc.mem_write(at, bytes(size)); uc.reg_write(UC_X86_REG_RAX, at)
    if old: uc.mem_write(at, bytes(uc.mem_read(old, min(size, sizes[old]))))
MEMV = ptr(ptr(ptr(0x180467980)))
hook_import(MEMV + 8, lambda uc: take(uc, uc.reg_read(UC_X86_REG_RDX))); hook_import(MEMV + 0x10, lambda uc: take(uc, uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_RDX)))
hook_import(MEMV + 0x88, lambda uc: uc.reg_write(UC_X86_REG_RAX, sizes[uc.reg_read(UC_X86_REG_RDX)]))
BITS = HEAP + 0xe2_0000; hook_import(0x1804677f0, resize); hook_import(0x1804677f8, lambda uc: u64(uc.reg_read(UC_X86_REG_RCX) + 0x10, 0))
LISTS = HEAP + 0xe3_0000
def point_list(c, w):
    k = R.choice([0, 1, 2, 3, 6]); pts = [dict(m_nControlPoint=cp(), m_bLocalCoords=flag(), m_vOffset=r3(40)) for _ in range(k)]
    if k > 1 and flag(0.2): pts[1] = dict(pts[0])
    def before():
        i32(OBJ + 0x1e8, k); u64(OBJ + 0x1f0, LISTS)
        for i, x in enumerate(pts): i32(LISTS + 20 * i, x["m_nControlPoint"], int(x["m_bLocalCoords"])); put(LISTS + 20 * i + 8, x["m_vOffset"])
    return dict(f=dict(m_nFieldOutput=R.choice([0, 0, *VECS]), m_pointList=pts, m_bPlaceAlongPath=flag(0.7), m_bClosedLoop=flag(), m_nNumPointsAlongPath=R.choice([20, 2, 5, 1])), before=before)


def average(c, w):
    e = R.choice([k for k, v in ENUMS["SetStatisticExpressionType_t"].items() if v >= -1]); a = R.choice([*SCALAR, 0])
    if flag(0.6) and a: rewrite(c, w, a, [F(R.choice([0.5, 1.25, 1.254, -2.0, 7.0])) for _ in range(w["n"])])
    m = R.choice([dict(m_nMapType=0), dict(m_nMapType=1, m_flMultFactor=between(-3, 3)), dict(m_nMapType=2, m_flInput0=between(-2, 1), m_flInput1=between(1, 5), m_flOutput0=between(-9, 9), m_flOutput1=between(-9, 9))])
    return dict(f=dict(m_nExpression=e, m_flDecimalPlaces=R.choice([lit(2), lit(0), lit(1), once(-1, 3)]), m_nOutControlPointNumber=R.choice([1, 5]), m_nOutVectorField=R.randint(0, 2), m_nField=a, m_flOutputRemap=dict(m_nType=9, **m)))


def box_volume(c, w):
    box = [[between(-90, 0) for _ in range(3)], [between(0, 90) for _ in range(3)]]
    return dict(f=dict(m_nOutControlPointNumber=R.choice([-1, 1, 5]), **RANGES(-10, 200, -99, 99)), box=box, before=lambda: put(c.BASE + 0x210, box[0] + box[1]))


def resting(c, w):
    """A point that may have stayed where it was."""
    i = cp()
    if flag(0.3): p = [F(x + R.choice([0.0, 0.0, R.uniform(-1e-3, 1e-3)])) for x in w["cps"][i][0]]; w["cps"][i][7] = p; put(c.CPS + 0xe0 * i + 0xc, p)
    return i


def velocity_of(c, w): return dict(f=dict(m_nCPInput=resting(c, w), m_nCPOutputVel=R.choice([-1, 1, 5]), m_bNormalize=flag(), m_nCPOutputMag=R.choice([-1, 2, 6]), m_nCPField=R.randint(-1, 3), m_vecComparisonVelocity=R.choice([VLIT([0, 0, 0]), vonce(500)])))


def random_active(c, w):
    t = w["time"]; nxt = R.choice([1.1754943508222875e-38, F(t - 0.5), F(t + 0.5), t]); a, b = R.choice([(0, 0), (0, 4), (1, 3), (-2, 9), (0, 63), (3, 1)])
    return dict(f=dict(m_nCP1=R.choice([1, 5]), m_nHeadLocationMin=a, m_nHeadLocationMax=b, m_flResetRate=R.choice([lit(0), once(-1, 3)])), state=dict(next=nxt), before=lambda: (put(SEED, [nxt]), [byte(c.CPS + 0xe0 * i + 0x90, 0) for i in range(4, 64)]), after=lambda: dict(leaves=dict(next=floats_at(SEED, 1)[0])))


def random_place(c, w):
    t = w["time"]; s = dict(since=R.choice([-HUGE, -HUGE, F(t - 1), F(t - 3), HUGE]), at=r3(40)); first = flag(0.1) 
    f = dict(m_bUseWorldLocation=flag(), m_bOrient=flag(), m_nCP1=R.choice([1, 5]), m_nHeadLocation=cp(), m_flReRandomRate=R.choice([lit(-1), once(-1, 4)]), m_vecCPMinPos=r3(90), m_vecCPMaxPos=r3(90), m_flInterpolation=R.choice([lit(1), once(-0.2, 1.3)]))
    return dict(f=f, **(dict() if first else dict(state=dict(place=s), before=lambda: (put(SEED, [s["since"], *s["at"]]), put(c.CPS + 0xe0 * f["m_nCP1"], w["cps"][1][0] if f["m_nCP1"] < 4 else [0.0] * 3)))), after=lambda: dict(leaves=dict(place=floats_at(SEED, 4))))


# ---- the events' lists: the type (+0x28) and the particles, before the collection's count takes the last ones off
raised = []
def on_event(uc, a, *_):
    l = uc.reg_read(UC_X86_REG_RCX); n = struct.unpack("<i", uc.mem_read(l + 0x18, 4))[0]; raised.append([struct.unpack("<i", uc.mem_read(l + 0x28, 4))[0], list(struct.unpack("<%di" % n, uc.mem_read(struct.unpack("<Q", uc.mem_read(l, 8))[0], 4 * n))) if n else []])
u.hook_add(UC_HOOK_CODE, on_event, begin=0x1800372f0, end=0x1800372f0)
def user_event(c, w):
    n = w["n"]; bit = R.choice([0, 0, 0, 1, 2]); kinds = [0, 64, 128, 4, 2]; up, down = R.choice(kinds), R.choice(kinds); heard = R.choice([-1, up | down, up, down, 0]); on = int(bool((up | down) & heard & 0xfff)); rewrite(c, w, 45, [R.choice([0, 1, 1, 2, 3, 5]) for _ in range(n)])
    def before(): i32(SEED, 1 << bit); byte(SEED + 4, on); raised.clear()
    def after():
        got = [[t, [p for p in l if p < n]] for t, l in raised]; k = killed[:]; killed[:] = sorted({p for t, l in got for p in l if t == 2}); return dict(raised=[x for x in got if x[1] and x[0]], killed=list(killed))
    return dict(f=dict(m_flInput=fin(lo=-1, hi=1), m_flRisingEdge=fin(lo=-1, hi=1), m_nRisingEventType=up, m_flFallingEdge=fin(lo=-1, hi=1), m_nFallingEventType=down), events=dict(before=bit, heard=heard & 0xfff), before=before, after=after)



def boxed(c, w, i, **k):
    """A model on point i, sometimes this system's own object."""
    h = W.model(c, w, i, **k); e = c.CPS + 0xe0 * i
    if h["rec"]: h["rec"]["kind"] = R.choice([0, 0, 1, 2, 3]); i32(e + 0xc0, h["rec"]["kind"])
    if "up" not in h:
        h["own"] = flag(0.9)
        if h["own"]: u64(e + 0x60, c.BASE); u64(c.BASE, W.KEEP)
    return h


def to_hitbox(c, w):
    i, n = R.randint(0, 3), w["n"]; h = W.model(c, w, i, snapshots=0.3, now=0.35); rewrite(c, w, 14, [R.choice([-1, 0x7fff, 9]) if flag(0.15) else R.randrange(R.choice([1, 3, 5])) for _ in range(n)]); rewrite(c, w, 15, [[unit() for _ in range(3)] for _ in range(n)])
    return dict(f=dict(m_modelInput={"m_nType": R.choice(["PM_TYPE_CONTROL_POINT"] * 14 + ["PM_TYPE_INVALID"]), "m_nControlPoint": i}, m_transformInput=tin(), m_flLifeTimeLerpStart=R.choice([0.0, 0.0, between(0, 3)]), m_flLifeTimeLerpEnd=R.choice([0.0, 1.0, between(0, 6), between(1, 6)]),
                       m_flPrevPosScale=R.choice([1.0, 0.0, between(-1, 2)]), m_HitboxSetName=W.SET(), m_bUseBones=flag(0.3), m_nLerpType=R.randint(0, 1), m_flInterpolation=RATIO()), hit=h)


def dampen(c, w):
    i = R.randint(0, 3); h = boxed(c, w, i, snapshots=0.5, now=0.6, ancestors=0.3); rewrite(c, w, 0, [r3(R.choice([15, 40, 90])) for _ in range(w["n"])])
    return dict(f=dict(m_nControlPointNumber=i, m_bBoundBox=flag(0.4), m_bOutside=flag(), m_bUseBones=flag(0.4), m_HitboxSetName=W.SET(), m_vecPosOffset=R.choice([VLIT([0, 0, 0]), vin(20)]), m_fDrag=R.choice([0.0, 0.1, 1.0, between(-0.3, 1.2)])), hit=h, before=lambda: None)


def hitbox_speed(c, w):
    i = R.randint(0, 3); h = W.model(c, w, i, snapshots=0.3, now=0.35)
    if flag(0.15): h.update(may=[False] * 3); [byte(DEF + 0x359 + k, 0) for k in range(3)]; h.pop("hitboxes", 0); W.NOW.clear(); W.NOW.update(h)
    for k in range(4): put(c.CPS + 0xe0 * k + 0xc, w["cps"][k][7])
    return dict(f=dict(m_nInControlPointNumber=i, m_nOutControlPointNumber=R.choice([5, 5, 5, -1, i]), m_nField=R.randint(-1, 2), m_nHitboxDataType=R.choice([0, 0, 1]), m_flInputMin=once(0, 5), m_flInputMax=once(0, 900), m_flOutputMin=once(), m_flOutputMax=once(),
                       m_nHeightControlPointNumber=R.choice([-1, -1, cp()]), m_vecComparisonVelocity=R.choice([VLIT([0, 0, 0]), vonce(300)]), m_HitboxSetName=W.SET()), hit=h)


hook_import(Q + 0x10 + 0x250, lambda uc: W.ret(uc, 32))


def vector_field(c, w):
    """A row of points and velocities; a snapshot from a file is one deep and one high."""
    i, m = R.randint(0, 3), R.choice([0, 1, 2, 5, 9, 9, 12]); h = W.model(c, w, i, snapshots=0, now=0.35); at = c.CPS + 0xe0 * i; s = W.COLS + 0x10; u.mem_write(W.COLS, bytes(0x1000)); f = {0: [r3(60) for _ in range(m)]}
    if flag(0.95): f[2] = [r3(R.choice([5, 300])) for _ in range(m)]
    u64(W.COLS, s); i32(s + 0xc, *[min(m, 1)] * 2); i32(s + 0x9e0, m); i32(s + 0x9e8, *[-1] * 49); u64(at + 0x78, W.COLS); wide = 4 * ((m + 3) // 4)
    for k, (a, v) in enumerate(f.items()):
        col = W.COLS + 0x1000 + 0x200 * k; u.mem_write(col, bytes(0x200)); u64(s + 0x28 + 8 * k, col); u64(s + 0x3a8 + 8 * k, 12); u64(s + 0x4a8 + 8 * k, 12 * wide); u64(s + 0x5a8 + 8 * k, 12 * wide); i32(s + 0x9e8 + 4 * a, k); i32(s + 0x128 + 4 * k, W.col_type(a))
        for p, x in enumerate(v): [put(col + (p // 4) * 48 + 16 * e + p % 4 * 4, [x[e]]) for e in range(3)]
    if m: h["snap"] = dict(count=m, fields=f)
    i32(0x18065c7d4, 10, 10); u64(c.BASE + 0x2d8 + 8 * 19, W.COLS + 0x2000)  # its two warnings, given ten times each; the attribute that is none has a constant
    if flag(0.7): h["bounds"] = [*r3(40), *r3(40)]; W.NOW["bounds"] = h["bounds"]
    local = R.choice([cp(), cp(), cp(), 70, -2]); o = w["cps"][max(0, min(63, local))][0] if 0 <= local < len(w["cps"]) else [0.0] * 3; far = R.choice([5, 30, 90]); rewrite(c, w, 0, [[F(x + y) for x, y in zip(o, r3(far))] for _ in range(w["n"])])
    return dict(f=dict(m_nControlPointNumber=i, m_nAttributeToWrite=R.choice([-1, 19, *VEC_OUT]), m_nLocalSpaceCP=local, m_flInterpolation=R.choice([lit(1), fin()]), m_vecScale=R.choice([VLIT([1, 1, 1]), vin(3)]), m_flBoundaryDampening=R.choice([0.0, between(0, 1)]),
                       m_bSetVelocity=flag(0.85), m_bLockToSurface=flag(0.4), m_flGridSpacing=R.choice([0.0, 32.0, between(1, 90), between(20, 90), -1.0])), hit=h)


def named_element(c, w, late=False):
    n, k = w["n"], R.choice([0, 1, 2, 4, 9]); some = lambda m: [R.choice([-1, R.randint(0, 9), R.randint(0, 9)]) for _ in range(m)]; a, b, o = some(k), some(R.choice([k, k, 0, 1, 2])), some(R.choice([0, 0, 1, 3]))
    names = {"from": a, "to": b, "other": o, "lo": min([0x7fffffff, *a]) if a else 0, "hi": max([0, *a])}; i, out = R.choice(SCALAR), R.choice([*SCALAR, 11]); rewrite(c, w, i, [F(R.choice([R.randint(-2, 11), R.uniform(-1, 10)])) for _ in range(n)])
    k = timed(c, w) if late else once_in_endcap(c, w, {}); g = k["f"]; keep = {x: g[x] for x in ("m_bProportional", "m_flRemapTime") if x in g}; first = k["before"]
    def before(): first(); i32(SEED + 4, len(a), names["lo"], names["hi"]); [(i32(SEED + at, len(l)), i32(SEED + at + 4, *l) if l else 0) for at, l in ((0x110, b), (0x214, o))]; i32(SEED + 0x10, *a) if a else 0
    return {**k, "f": dict(keep, m_nFieldInput=i, m_nFieldOutput=out), "state": {**k["state"], "names": names}, "before": before}


def own_number(c, w): n = w["n"]; whole = lambda: R.choice([lit(R.randint(-3, 22)), once(-3, 22)]); return dict(f=dict(m_nFieldOutput=R.choice(SCALAR), m_nInputMin=whole(), m_nInputMax=whole(), m_flOutputMin=once(-1, 3), m_flOutputMax=once(-1, 3), m_bActiveRange=flag(), m_nSetMethod=METHOD()))


def lazy(c, w):
    """The values behind the ones worked out are the emulator's memory: those particles count as left alone."""
    n = w["n"]; first = R.choice([lit(1), once(), fin((21,)), fin((21,))]); wide = first["m_nType"] in (2, 21, 23)
    if wide: a = first.setdefault("m_nScalarAttribute", 3); rewrite(c, w, a, [F(R.randint(0, 1)) for _ in range(n)])
    def after():
        if not wide: return {}
        return dict(tail=[p for p in range(n) if p * 2 + 1 >= n])
    return dict(f=dict(m_flComparsion1=first, m_flComparsion2=fin(), m_flCullTime=R.choice([lit(0), fin(lo=-1, hi=3)])), after=after)


def from_model(c, w):
    i = cp(); on = flag(0.8); out = R.choice([*SCALAR, 9, 11, 14, 0]); a = R.choice([19, 19, 18, 5, out])
    return dict(f=dict(m_nControlPointNumber=i, m_nFieldOutput=out, m_nFieldOutputAnim=a, **RANGES(-3, 1), m_nSetMethod=METHOD()), objectOn=i if on else -1, before=lambda: u64(c.CPS + 0xe0 * i + 0x60, c.BASE if on else 0))


hook_import(Q + 0x10 + 0xc0, lambda uc: (uc.mem_write(uc.reg_read(UC_X86_REG_RDX), b"\xff" * 4), uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RDX))))


def vortices(c, w):
    m = R.choice([0, 1, 2, 5]); rewrite(c, w, 0, [r3(40) for _ in range(w["n"])]); cur = {0: [r3(40) if flag(0.9) else list(w["cur"][0][0]) for _ in range(m)], 3: [R.choice([0.0, between(1, 90)]) for _ in range(m)], 7: [unit() for _ in range(m)], 12: [between(0, 6.3) for _ in range(m)]}; parent_bank(m, cur)
    return dict(f=dict(m_flForceScale=between(-300, 300), m_vecTwistAxis=R.choice([[0, 0, 1], r3(1), r3(5)]), m_bFlipBasedOnYaw=flag()), parent=dict(count=m, cur=cur), before=lambda: u64(c.BASE + 0x28, PAR))



TREE = HEAP + 0xe4_0000  # the collection's tree of boxes as 0x180052520 leaves it for 1024 particles
def intra(c, w):
    n = w["n"]; at = [r3(R.choice([6, 30])) for _ in range(n)]; at = [list(R.choice(at)) if flag(0.05) else a for a in at]; rewrite(c, w, 0, at); rad = w["cur"][3]; low = R.choice([1.0, 1.0, 0.4])
    lo = [F(low * min(a[k] - r for a, r in zip(at, rad))) for k in range(3)]; hi = [F(low * max(a[k] + r for a, r in zip(at, rad))) for k in range(3)]; on = flag(0.95)
    put(c.BASE + 0x210, lo + hi); byte(c.BASE + 0x8c2, 8 if on else 0)
    u.mem_write(TREE, bytes(0x8000)); i32(TREE + 4, 32, 0, 0, 1024); [u64(TREE + at, TREE + to) for at, to in ((0x138, 0x200), (0x140, 0x400), (0x160, 0x1000), (0x168, 0x3000), (0x170, 0x4000), (0x178, 0x5000))]; u64(c.BASE + 0xb8, TREE); i32(c.BASE + 0x7c, 64)
    return dict(f=dict(m_flAttractionMinDistance=between(0, 20), m_flAttractionMaxDistance=between(0, 30), m_flAttractionMaxStrength=between(-9, 9), m_flRepulsionMinDistance=R.choice([4.0, between(0, 20)]), m_flRepulsionMaxDistance=R.choice([4.0, between(0, 40)]), m_flRepulsionMaxStrength=between(-9, 9), m_bUseAABB=flag(0.8)), **(dict(box=[lo, hi]) if on else {}))



def beam(c, w):
    names = ["m_nCPPosition", "m_nCPVelocity", "m_nCPMisc", "m_nCPColor", "m_nCPInvalidColor", "m_nCPExtraArcData"]; good = between(0, 5); start = F(w["time"] - R.choice([0.0, between(0, 1), between(0, 20)]))
    at = [r3(100), r3(500), [float(R.randint(0, 3)), good, R.choice([0.0, 1.0, unit(), unit(), unit()])], [unit()] * 3, [unit(), 0.0, 1.0], [R.choice([good, between(0, 5), between(0, 2)]), 0.0, between(0, 3)]]
    w["cps"].extend([list(w["cps"][0]) for _ in range(2)])
    for i, p in enumerate(at): w["cps"][i][0] = p; put(c.CPS + 0xe0 * i, p)
    return dict(f={**{k: i for i, k in enumerate(names)}, "m_vGravity": R.choice([[0.0, 0.0, -800.0], r3(900)]), "m_flArcMaxDuration": R.choice([3.0, between(0, 6)]), "m_flSegmentBreak": R.choice([0.025, between(0, 0.5)]), "m_flArcSpeed": R.choice([0.2, between(-0.2, 1)])},
                state=dict(start=start), before=lambda: put(SEED, [start]), after=lambda: dict(leaves=dict(start=floats_at(SEED, 1))))



def ground(c, w):
    i, o = cp(), R.choice([cp(), 5]); near = R.choice([32.0, between(0, 60)]); rate = R.choice([0.0, 1.0, between(0, 4), between(-1, 0)]); quat = lambda: (lambda v: [F(x / math.sqrt(sum(y * y for y in v))) for x in v])([R.uniform(-1, 1) for _ in range(4)])
    seen = flag(0.8); s = dict(now=quat(), to=quat(), at=[F(x + R.uniform(-30, 30)) for x in w["cps"][i][0]] if flag(0.8) else [3.4028234663852886e38] * 3, since=F(w["time"] - between(0, 3)))
    if flag(0.1): w["dt"] = 0.0; put(c.BASE + 0x64, [0.0])
    def before(): put(SEED, s["now"] + s["to"] + s["at"] + [s["since"]]); i32(SEED + 0x30, 0); byte(SEED + 0x34, seen); put(OBJ + 0x1e8, [F(near * near)])
    return hits(dict(f=dict(m_flInterpRate=rate, m_flTolerance=near, m_flMaxTraceLength=R.choice([128.0, between(1, 300)]), m_flTraceOffset=R.choice([64.0, between(-9, 90)]), m_nTraceSet=R.choice(SETS), m_nInputCP=i, m_nOutputCP=o, m_bIncludeWater=flag()),
                     state=dict(s, seen=seen), before=before, after=lambda: dict(leaves=dict(now=floats_at(SEED, 4), to=floats_at(SEED + 0x10, 4), at=floats_at(SEED + 0x20, 3), since=floats_at(SEED + 0x2c, 1)))))


def env_cull(c, w):
    n = w["n"]; rewrite(c, w, 1, [-1.0 if flag(0.3) else between(0, 4) for _ in range(n)])
    return dict(f=dict(m_vecTestDir=R.choice([[0.0, 0.0, 1.0], r3(1)]), m_vecTestNormal=R.choice([[0.0] * 3, *NORMALS]), m_bCullOnMiss=flag(), m_bStickInsteadOfCull=flag(), m_nRTEnvCP=R.choice([-1, 0, 2]), m_nComponent=R.randint(0, 2)), env=NAMED, state=dict(env=NAMED))


hook_import(MEMV + 0x18, lambda uc: None); hook_import(0x1804678d8, lambda uc: None)  # Free, CBufferString::Purge
u.mem_write(0x180426d00, bytes.fromhex("c7412000000000c3")); u.mem_write(0x180266550, b"\xc3"); u.mem_write(0x180426db0, b"\xc3")  # RemapDensityToVector's log of one cell
u.mem_write(0x18036db4e, b"\x90" * 6 if u.mem_read(0x18036db4e, 1)[0] == 0x0f else b"\x90" * 2)  # a big grid is filled by this thread too
def dense(c, w, extra):
    """Particles near and far, some smeared over the whole grid."""
    n = w["n"]; wide = R.choice([5, 40, 40, 300]); rewrite(c, w, 0, [r3(wide) for _ in range(n)]); rewrite(c, w, 3, [R.choice([0.0, between(0, 3), between(0, 40), between(-5, 60)]) for _ in range(n)])
    put(c.BASE + 0x258, [HUGE] * 3 + [-HUGE] * 3); put(DEF + 0x264, [-10.0] * 3 + [10.0] * 3)
    return dict(f=dict(m_flRadiusScale=R.choice([1.0, 2.0, between(-1, 5)]), **extra))


def density_to_vector(c, w):
    k = dense(c, w, dict(m_nFieldOutput=R.choice(VECS), m_flDensityMin=R.choice([0.0, between(-1, 2)]), m_flDensityMax=R.choice([0.0, 3.0, between(0, 4)]), m_vecOutputMin=r3(9), m_vecOutputMax=r3(9), m_bUseParentDensity=flag(), m_nVoxelGridResolution=R.choice([16, 5, 8, 24, 33])))
    if flag(): rewrite(c, w, 0, [[R.uniform(-2, 26) for _ in range(3)] for _ in range(w["n"])]) # where the grid's own numbers are
    up, on = flag(), flag(0.7); m = R.choice([0, 1, 5, 9]); cur = {0: [[R.uniform(-2, 26) for _ in range(3)] for _ in range(m)], 3: [between(0, 30) for _ in range(m)], 7: [unit() for _ in range(m)]}
    if up: parent_bank(m, cur); k["parent"] = dict(count=m, cur=cur)
    other = up and k["f"]["m_bUseParentDensity"]
    if on: k["alphas"] = "parent" if other else "own"
    def before(): u64(c.BASE + 0x28, PAR if up else 0); byte((PAR if other else c.BASE) + 0x467, 4 if on else 0)
    return {**k, "before": before, "after": lambda: (byte(c.BASE + 0x467, 4), {})[1]}


VIEW = [None]
def view_setup(uc):
    v, at = VIEW[0], uc.reg_read(UC_X86_REG_R8); uc.reg_write(UC_X86_REG_RAX, int(bool(v)))
    if not v: return
    put(at, v["origin"] + v["angles"] + [v["fov"], v["aspect"]]); put(at + 0x288, v["toScreen"])
    for i, p in enumerate(v["planes"]):
        for k in range(3): put(at + 0x30 + i // 4 * 0xa0 + 0x10 * k + i % 4 * 4, [p[k]]); put(at + 0xa0 + i // 4 * 0xa0 + 0x10 * k + i % 4 * 4, [abs(p[k])])
        put(at + 0x60 + i // 4 * 0xa0 + i % 4 * 4, [p[3]])
hook_import(Q + 0x10 + 0x2e0, view_setup); hook_import(Q + 0x10 + 0x90, lambda uc: (put(uc.reg_read(UC_X86_REG_RDX), [0.0, 0.0, 1.0]), uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RDX))))


def a_view():
    """A camera, sometimes looking straight up or down or held askew."""
    if flag(0.15): VIEW[0] = None; return {}
    o, an = r3(R.choice([5, 60])), [R.choice([between(-90, 90), between(-20, 20), 90.0, -90.0, 80.0, 0.0]), between(-180, 180), R.choice([0.0, 0.0, between(-90, 90)])]; p, y, r = (math.radians(x) for x in an)
    fw = [math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), -math.sin(p)]; ri = [-math.sin(r) * math.sin(p) * math.cos(y) + math.cos(r) * math.sin(y), -math.sin(r) * math.sin(p) * math.sin(y) - math.cos(r) * math.cos(y), -math.sin(r) * math.cos(p)]
    up = [ri[1] * fw[2] - ri[2] * fw[1], ri[2] * fw[0] - ri[0] * fw[2], ri[0] * fw[1] - ri[1] * fw[0]]; fov, asp = between(20, 120), R.choice([1.0, 16 / 9, between(0.4, 3)]); w = math.tan(math.radians(fov / 2)); h = w / asp; near, far = 4.0, 20000.0; d = far / (far - near)
    at = lambda v, s, m=0: [F(x * s) for x in v] + [F(m - s * sum(a * b for a, b in zip(v, o)))]; side = lambda v, s, t: [F((s * a + t * b) / math.hypot(1, t)) for a, b in zip(v, fw)] + [0.0]
    VIEW[0] = dict(origin=o, angles=an, fov=fov, aspect=F(asp), toScreen=at(ri, 1 / w) + at(up, 1 / h) + at(fw, d, -near * d) + at(fw, 1), planes=[side(ri, 1, w), side(ri, -1, w), side(up, 1, h), side(up, -1, h), [F(x) for x in fw] + [near], [F(-x) for x in fw] + [-far]])
    return dict(view=VIEW[0])


def on_target(c, w):
    u64(DEF, 0x1804d5278); v = a_view(); o = v["view"]["origin"] if v else [0.0] * 3; to = R.choice([vin(90), vin(90), VLIT(r3(200)), VLIT(o)])
    return dict(f=dict(m_vecTargetPosition=to, m_bOututBehindness=flag(0.8), m_nBehindFieldOutput=R.choice([-1, *SCALAR, *SCALAR]), m_flBehindOutputRemap=remapped(), m_nBehindSetMethod=METHOD()), **v)


def remapped(): return R.choice([dict(m_nType=9, m_nMapType=0), dict(m_nType=9, m_nMapType=1, m_flMultFactor=between(-3, 3)), dict(m_nType=9, m_nMapType=2, m_flInput0=between(-2, 1), m_flInput1=between(1, 5), m_flOutput0=between(-9, 9), m_flOutput1=between(-9, 9))])
def across(c, w): u64(DEF, 0x1804d5278); rewrite(c, w, 0, [[between(-120, 120), between(-120, 120), R.choice([0.0, between(-9, 9)])] for _ in range(w["n"])])
def to_edge(c, w): across(c, w); return dict(f=dict(m_nFieldOutput=R.choice(SCALAR), m_flMaxDistFromEdge=R.choice([lit(20), lit(0), fin(lo=-5, hi=90)]), m_flOutputRemap=remapped(), m_nSetMethod=METHOD()))
def turn_to(c, w): across(c, w); return dict(f=dict(m_vecTargetPosition=vin(120), m_flOutputRemap=remapped(), m_nSetMethod=METHOD(), m_flScreenEdgeAlignmentDistance=R.choice([lit(0), lit(20), fin(lo=-5, hi=90)])))


SPECS = {
    "ScreenSpacePositionOfTarget": on_target, "ScreenSpaceDistanceToEdge": to_edge, "ScreenSpaceRotateTowardTarget": turn_to,
    "DensityForce": lambda c, w: dense(c, w, dict(m_flForceScale=between(-9, 9), m_flTargetDensity=R.choice([0.0, 1.0, between(0, 2)]))),
    "Diffusion": lambda c, w: dense(c, w, dict(m_nFieldOutput=R.choice(VECS), m_nVoxelGridResolution=R.choice([16, 1, 8, 20, 33]))),
    "RemapDensityGradientToVectorAttribute": lambda c, w: dense(c, w, dict(m_nFieldOutput=R.choice([21, 21, *VECS]))), "RemapDensityToVector": density_to_vector,
    "SetCPOrientationToGroundNormal": ground, "RtEnvCull": env_cull,
    "TeleportBeam": beam,
    "IntraParticleForce": intra,
    "RemapParticleCountToScalar": own_number, "LazyCullCompareFloat": lazy, "SequenceFromModel": from_model, "ParentVortices": vortices,
    "LagCompensation": simple(lambda: dict(m_nDesiredVelocityCP=R.choice([cp(), cp(), cp(), -1]), m_nLatencyCP=R.choice([cp(), cp(), cp(), -1, 9]), m_nLatencyCPField=R.randint(-1, 3), m_nDesiredVelocityCPField=R.randint(-1, 3))),
    "VectorFieldSnapshot": vector_field, "MoveToHitbox": to_hitbox, "ModelDampenMovement": dampen, "RemapAverageHitboxSpeedtoCP": hitbox_speed,
    **{f"RemapNamedModel{k}EndCap": named_element for k in ("Sequence", "BodyPart", "MeshGroup")}, **{f"RemapNamedModel{k}OnceTimed": lambda c, w: named_element(c, w, True) for k in ("Sequence", "BodyPart", "MeshGroup")},
    "ReinitializeScalarEndCap": lambda c, w: once_in_endcap(c, w, dict(m_nFieldOutput=R.choice(SCALAR), m_flOutputMin=between(-1, 2), m_flOutputMax=between(-1, 2))),
    "RemapScalarEndCap": lambda c, w: once_in_endcap(c, w, dict(m_nFieldInput=R.choice(SCALAR), m_nFieldOutput=R.choice(SCALAR), **RANGES())),
    "RemapParticleCountOnScalarEndCap": lambda c, w: once_in_endcap(c, w, dict(m_nFieldOutput=R.choice(SCALAR), m_nInputMin=R.randint(-2, 6), m_nInputMax=R.randint(-2, 14), m_flOutputMin=between(-1, 9), m_flOutputMax=between(-1, 9), m_bBackwards=flag(), m_nSetMethod=METHOD())),
    "RemapScalarOnceTimed": timed, "LerpEndCapVector": lerp_end,
    "RemapVectorComponentToScalar": simple(lambda: dict(m_nFieldInput=R.choice(VECS), m_nFieldOutput=R.choice([*SCALAR, 0, 6]), m_nComponent=R.randint(0, 2))),
    "CylindricalDistanceToTransform": simple(lambda: dict(m_nFieldOutput=R.choice(SCALAR), m_flInputMin=fin(lo=0, hi=60), m_flInputMax=R.choice([lit(64), fin(lo=0, hi=200)]), m_flOutputMin=fin(), m_flOutputMax=fin(), m_TransformStart=tin(), m_TransformEnd=tin(), m_nSetMethod=METHOD(), m_bActiveRange=flag(), m_bAdditive=flag(), m_bCapsule=flag())),
    "PercentageBetweenTransformsVector": simple(lambda: dict(m_nFieldOutput=R.choice(VEC_OUT), **span("m_flInputMin", "m_flInputMax", -1, 2), m_vecOutputMin=r3(9), m_vecOutputMax=r3(9), m_TransformStart=tin(), m_TransformEnd=tin(), m_nSetMethod=METHOD(), m_bActiveRange=flag(0.4), m_bRadialCheck=flag())),
    "PercentageBetweenTransformLerpCPs": simple(lambda: dict(m_nFieldOutput=R.choice(SCALAR), **span("m_flInputMin", "m_flInputMax", -1, 2), m_TransformStart=tin(), m_TransformEnd=tin(), m_nOutputStartCP=cp(), m_nOutputStartField=R.randint(-1, 4), m_nOutputEndCP=cp(), m_nOutputEndField=R.randint(-1, 4), m_nSetMethod=METHOD(), m_bActiveRange=flag(0.4), m_bRadialCheck=flag())),
    "RemapDistanceToLineSegmentToScalar": simple(lambda: dict(m_nCP0=cp(), m_nCP1=cp(), **span("m_flMinInputValue", "m_flMaxInputValue", 0, 200), m_bInfiniteLine=flag(), m_nFieldOutput=R.choice(SCALAR), **span("m_flMinOutputValue", "m_flMaxOutputValue", -9, 9))),
    "RemapDistanceToLineSegmentToVector": simple(lambda: dict(m_nCP0=cp(), m_nCP1=cp(), **span("m_flMinInputValue", "m_flMaxInputValue", 0, 200), m_bInfiniteLine=flag(), m_nFieldOutput=R.choice(VEC_OUT), m_vMinOutputValue=r3(9), m_vMaxOutputValue=r3(9))),
    "RampScalarSplineSimple": simple(lambda: dict(m_Rate=between(-9, 9), **dict(zip(("m_flStartTime", "m_flEndTime"), window(0, 1.1))), m_nField=R.choice(SCALAR), m_bEaseOut=flag())),
    "QuantizeFloat": simple(lambda: dict(m_InputValue=R.choice([lit(0), lit(0.25), fin()]), m_nOutputField=R.choice([*SCALAR, 4, 12, 20, 5]))),
    "DirectionBetweenVecsToVec": simple(lambda: dict(m_nFieldOutput=R.choice(VEC_OUT), m_vecPoint1=vin(50), m_vecPoint2=vin(50))),
    "RemapTransformVisibilityToVector": simple(lambda: dict(m_nSetMethod=METHOD(), m_TransformInput=tin(), m_nFieldOutput=R.choice(VEC_OUT), **span("m_flInputMin", "m_flInputMax", -1, 2), m_vecOutputMin=r3(9), m_vecOutputMax=r3(9), m_flRadius=between(0, 9))),
    "RemapTransformToVelocity": simple(lambda: dict(m_TransformInput=tin())), "GlobalLight": light,
    "DragRelativeToPlane": simple(lambda: dict(m_flDragAtPlane=once(-0.5, 2), m_flFalloff=R.choice([lit(1), lit(0), once(-5, 200)]), m_bDirectional=flag(), m_vecPlaneNormal=R.choice([VLIT([0, 0, 1]), vonce(2)]), m_nControlPointNumber=cp())),
    "LerpToInitialPosition": to_initial, "RemapVectorToRotations": rotations, "RemapGravityToVector": gravity, "ChladniWave": chladni,
    "ReadFromNeighboringParticle": neighbour, "InheritFromPeerSystem": peers, "PinRopeSegmentParticleToParent": pin_rope, "LockToPointList": point_list,
    "RemapVectortoCP": lambda c, w: dict(f=dict(m_nOutControlPointNumber=R.choice([-1, 1, 5]), m_nFieldInput=R.choice(VECS), m_nParticleNumber=R.randint(-1, w["n"] + 1))),
    "SetCPOrientationToDirection": lambda c, w: dict(f=dict(m_nInputControlPoint=resting(c, w), m_nOutputControlPoint=R.choice([cp(), 6]))), "SetUserEvent": user_event,
    "RemapDotProductToCP": simple(lambda: dict(m_nInputCP1=cp(), m_nInputCP2=cp(), m_nOutputCP=R.choice([2, 6]), m_nOutVectorField=R.randint(-1, 3), m_flInputMin=once(-1, 1), m_flInputMax=once(-1, 1), m_flOutputMin=once(), m_flOutputMax=once())),
    "RemapAverageScalarValuetoCP": average, "RemapBoundingVolumetoCP": box_volume,
    "QuantizeCPComponent": simple(lambda: dict(m_flInputValue=once(-20, 20), m_nCPOutput=R.choice([1, 6]), m_nOutVectorField=R.randint(-1, 3), m_flQuantizeValue=R.choice([lit(0), lit(0.5), once()]))),
    "SetControlPointToCPVelocity": velocity_of, "SetControlPointOrientationToCPVelocity": lambda c, w: dict(f=dict(m_nCPInput=resting(c, w), m_nCPOutput=R.choice([cp(), 6]))),
    "SetControlPointPositionToRandomActiveCP": random_active, "SetRandomControlPointPosition": random_place,
}

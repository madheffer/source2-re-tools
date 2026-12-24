"""More classes for op2_emu.py (python op2_emu.py out.json rounds seed "" op5_cases): the endcap's operators, three older forces, and
the force that asks the collection's query.
`query`: the wind (vf 0x198), the gravity (vf 0x268), whether there is water below z = 0 (vf 0x260, the tool scenes' 0x18146e390)
and the gravity C_OP_BasicMovement set on the generator (+0x1e0). vf 0x278 answers 0, as every query does."""
from op2_emu import *
from op2_emu import R, F, r3
from op2_emu import once, lit, fin, vin, tin
from unicorn.x86_const import *
from op2_cases import between, flag, SCALAR

QUERY, now = HEAP + 0xaf_0000, {}
reg = lambda uc, r: uc.reg_read(r)
stack = lambda uc: struct.unpack("<9Q", uc.mem_read(reg(uc, UC_X86_REG_RSP), 72))
AL = lambda uc, v: uc.reg_write(UC_X86_REG_RAX, int(v))
every = lambda uc, at, v, n: [put(at + 48 * b, [v[0]] * 4 + [v[1]] * 4 + [v[2]] * 4) for b in range(n)]


def wind(uc): at = reg(uc, UC_X86_REG_RDX); put(at, now["wind"]); AL(uc, at)
def gravity(uc): every(uc, stack(uc)[6], now["gravity"], reg(uc, UC_X86_REG_R9) & 0xffffffff); AL(uc, 1)
def nothing(uc): every(uc, stack(uc)[6], [0.0] * 3, reg(uc, UC_X86_REG_R9) & 0xffffffff); AL(uc, 1)
def water(uc):
    lo, hi = (struct.unpack("<3f", uc.mem_read(reg(uc, UC_X86_REG_RDX) + o, 12)) for o in (0, 12)); st = stack(uc)
    if not now["water"] or max(lo[0], lo[1]) > 16384 or lo[2] > 0 or min(hi) < -16384: return AL(uc, 0)
    put(reg(uc, UC_X86_REG_R9), [0.0] * 3); put(st[5], [0.0, 0.0, 1.0])
    for b in range(reg(uc, UC_X86_REG_R8) & 0xffffffff):
        put(st[8] + 16 * b, [1.0 if z < 0 else 0.0 for z in struct.unpack("<4f", uc.mem_read(st[6] + 48 * b + 32, 16))])
    AL(uc, 1)


u64(QUERY, QUERY + 0x10)
for slot, answer in ((0x198, wind), (0x260, water), (0x268, gravity), (0x278, nothing)): hook_import(QUERY + 0x10 + slot, answer)


def external_wind(c, w):
    B = c.BASE; small = flag(0.3); near = 5 if flag() else 200
    q = dict(wind=R.choice([[0.0] * 3, r3(300)]), gravity=R.choice([[0.0, 0.0, -800.0], r3(900)]), water=flag(0.6), own=R.choice([[0.0, 0.0, -800.0], r3(900)]))
    box = [[between(-100, 0) for _ in range(3)], [between(0, 100) for _ in range(3)]]
    if flag(0.2): box[0][2] = 3.0
    if flag(0.1): box[1][1] = -20000.0; box[0][1] = -20001.0
    f = dict(m_vecSamplePosition=vin(near, R.choice([(0, 7, 11, 12, 15), (3, 3, 3)])), m_vecScale=R.choice([VLIT([1.0] * 3), vin(4)]), m_bSampleWind=flag(0.7), m_bSampleWater=flag(), m_bDampenNearWaterPlane=flag(), m_bSampleGravity=flag(0.6), m_vecGravityForce=vin(300),
             m_bUseBasicMovementGravity=flag(), m_flLocalGravityScale=fin(lo=-1, hi=2), m_flLocalBuoyancyScale=fin(lo=-2, hi=1), m_vecBuoyancyForce=vin(300))
    if small: f["m_vecSamplePosition"] = VLIT(r3(50))
    held = dict(until=F(w["time"] + between(-0.1, 0.1)), flow=r3(50), gravity=r3(50), at=f["m_vecSamplePosition"]["m_vLiteralValue"] if small else r3(9), wet=flag()) if small or flag(0.3) else None

    def before():
        now.update(q); put(B + 0x210, box[0] + box[1]); u64(B + 0x1d8, QUERY); put(OBJ + 0x1e0, q["own"])
        if held: put(SEED, [held["until"], *held["flow"], *held["gravity"], *held["at"]]); byte(SEED + 0x28, int(held["wet"]))
    def after(): u64(B + 0x1d8, Q); return dict(sample=[*struct.unpack("<10I", u.mem_read(SEED, 40)), u.mem_read(SEED + 0x28, 1)[0]])
    return dict(f=f, query=q, box=box, before=before, after=after, **(dict(state=dict(sample=held)) if held else {}))


def in_endcap(make):
    """In its endcap (+0x8c1 bit 0x40) since +0x5c, or not."""
    def one(c, w):
        B, on, since = c.BASE, flag(0.85), F(between(-0.3, 1) * w["time"]); f, start = make(w)
        def before():
            byte(B + 0x8c1, 0x40 if on else 0); put(B + 0x5c, [since])
            if start is not None: put(SEED, [start])
        def after(): byte(B + 0x8c1, 0); return {}
        return dict(f=f, endcap=dict(on=on, since=since), before=before, after=after, **(dict(state=dict(start=start)) if start is not None else {}))
    return one


timed_decay = in_endcap(lambda w: (dict(m_flDecayTime=once(-0.5, 1.5)), None))
endcap_decay = in_endcap(lambda w: ({}, None))
lerp_endcap = in_endcap(lambda w: (dict(m_nFieldOutput=R.choice([*SCALAR, 6, 0]), m_flOutput=between(-3, 3), m_flLerpTime=R.choice([0.0, 1.0, between(0, 2)])), R.choice([None, F(between(0, 1) * w["time"])])))
random_force = lambda c, w: dict(f=dict(m_MinForce=r3(300), m_MaxForce=r3(300)))
twist = lambda c, w: dict(f=dict(m_fForceAmount=between(-300, 300), m_TwistAxis=R.choice([[0.0, 0.0, 1.0], r3(3)]), m_bLocalSpace=flag(), m_nControlPointNumber=R.randint(0, 3)))
attract = lambda c, w: dict(f=dict(m_vecComponentScale=R.choice([[1.0] * 3, r3(2)]), m_fForceAmount=fin(lo=-400, hi=400), m_fMinimumDistance=R.choice([lit(0), fin(lo=0, hi=150)]), m_fFalloffPower=R.choice([2.0, 0.0, 1.0, 0.5, -0.3, 300.0, between(-3, 3)]),
                                   m_TransformInput=tin(), m_fForceAmountMin=fin(lo=-100, hi=200), m_bApplyMinForce=flag()))

SPECS = dict(ExternalWindForce=external_wind, EndCapTimedDecay=timed_decay, EndCapDecay=endcap_decay, LerpEndCapScalar=lerp_endcap, RandomForce=random_force, TwistAroundAxis=twist, AttractToControlPoint=attract)

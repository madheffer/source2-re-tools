"""More classes for op2_emu.py (python op2_emu.py out.json rounds seed "" op4_cases): the operators that act on the child
collections. `kids`: each child's group and the place all its points start at."""
from op2_emu import *
from op2_emu import R, F, r3
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
from op2_cases import between, flag, SCALAR
from op3_cases import ANY

SOME = lambda: [dict(group=R.choice([3, 3, 0]), at=r3(90)) for _ in range(R.randint(0, 6))]
FIRST = lambda n: R.choice([lit(0), lit(0), lit(R.randint(0, n + 1)), dict(m_nType=2, m_nMapType=0, m_flRandomMin=0.0, m_flRandomMax=F(n), m_nRandomMode=0, m_bHasRandomSignFlip=False)])


def onto_children(c, w):
    n = w["first"] + w["n"]
    return dict(kids=SOME(), f=dict(m_nChildGroupID=R.choice([3, 3, 3, 0]), m_nFirstControlPoint=R.choice([1, 1, 7, 58]), m_nNumControlPoints=R.choice([1, 3, 12, 40]), m_nFirstSourcePoint=FIRST(n),
                                      m_bReverse=flag(), m_bSetOrientation=flag(0.7), m_nOrientation=R.choice([0, 1, 1, 2, 4, 4])))


def each_child(c, w):
    n = w["first"] + w["n"]
    return dict(kids=SOME(), f=dict(m_nChildGroupID=R.choice([3, 3, 3, 0]), m_nFirstControlPoint=R.choice([1, 7, 63]), m_nNumControlPoints=R.choice([1, 3, 12, 12]), m_nParticleIncrement=R.choice([lit(1), lit(1), lit(-1), lit(-n - 1), lit(0)]),
                                      m_nFirstSourcePoint=FIRST(n), m_bSetOrientation=flag(0.3), m_nOrientationField=R.choice([19, 21, 21, 6]), m_bNumBasedOnParticleCount=flag()))


def each_child_from(c, w):
    n = w["first"] + w["n"]; first = R.randint(0, n)
    return dict(kids=SOME(), f=dict(m_nChildGroupID=R.choice([3, 3, 3, 0]), m_nFirstControlPoint=R.choice([1, 7, 63]), m_nNumControlPoints=R.choice([1, 3, 12, 12]), m_nParticleIncrement=R.choice([1, 1, 0]), m_nFirstSourcePoint=first,
                                      m_bNumBasedOnParticleCount=flag(), m_nAttributeToRead=R.choice([0, 2, 21, 6, 3, 7, 18, 9, 13, 11, 19]), m_nCPField=R.randint(0, 4)))


# ---- the operators on whole collections: the restart 0x18003ff50 and the stop 0x18004c500 only note who was called and how
NEVER = -3.4028234663852886e38
calls = []
def noting(at, note):
    u.mem_write(at, b"\xc3"); u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: calls.append(note(uc.reg_read(UC_X86_REG_RCX), uc)), begin=at, end=at)
noting(0x18003ff50, lambda b, uc: (b, "restart", uc.reg_read(UC_X86_REG_RDX) & 0xffffffff))
noting(0x18004c500, lambda b, uc: (b, "stop", uc.reg_read(UC_X86_REG_R8) & 0xff, uc.mem_read(uc.reg_read(UC_X86_REG_RSP) + 0x28, 1)[0]))
at_kid = lambda b: (b - KIDS) // 0x6000 if b >= KIDS else -1


def on_collections(make):
    def one(c, w):
        """Each child's clock, live particles, +0x8bc (1 not run yet, 0x40 held back) and +0x8c1 (0x40 in its endcap)."""
        kids = [dict(group=R.choice([3, 3, 0]), at=[0.0] * 3, time=R.choice([NEVER, 0.0, between(0, 9), between(0, 9)]), live=R.choice([0, 0, 5]), bits=R.choice([0, 1, 0x40, 0x41]), stop=R.choice([0, 0, 0x40])) for _ in range(R.randint(0, 7))]
        f, start, state, stopped = make(w); byte(c.BASE + 0x8c1, 2 if stopped else 0)
        def before(): calls.clear(); u.mem_write(SEED, bytes(16)); start()
        def after():
            byte(c.BASE + 0x8c1, 0)
            return dict(after=dict(times=[struct.unpack("<I", u.mem_read(KIDS + 0x6000 * i + 0x50, 4))[0] for i in range(len(kids))], calls=[[at_kid(x[0]), *x[1:]] for x in calls], ctx=list(struct.unpack("<4I", u.mem_read(SEED, 16)))))
        return dict(kids=kids, f=f, state=state, stopped=stopped, before=before, after=after)
    return one


def choose(w):
    done = flag(0.1)
    return dict(m_nChildGroupID=R.choice([3, 3, 0]), m_flNumberOfChildren=R.choice([lit(1), lit(R.randint(0, 6)), lit(between(0, 5)), once(-1, 5)])), lambda: byte(SEED, int(done)), dict(chosen=done), flag(0.1)


def enable(w):
    begun, running = flag(0.8), R.randint(0, 3); n = w["first"] + w["n"]
    return (dict(m_nChildGroupID=R.choice([3, 3, 0]), m_nFirstChild=R.choice([0, 0, 1, 2, n - 2]), m_nNumChildrenToEnable=R.choice([lit(-1), lit(-1), lit(R.randint(0, 6)), once(0, 5)]), m_bDisableChildren=flag(), m_bPlayEndcapOnStop=flag(), m_bDestroyImmediately=flag(0.3)),
            lambda: (byte(SEED, int(begun)), i32(SEED + 4, running)), dict(enabled=dict(begun=begun, running=running)), False)


def restart(w):
    since, long = F(between(0, w["time"])), F(between(0, 2))
    return (dict(m_flDurationMin=between(0, 3), m_flDurationMax=between(0, 3), m_nCP=R.choice([-1, -1, 0, 2, 3]), m_nCPField=R.choice([-1, 0, 1, 2, 2]), m_nChildGroupID=R.choice([3, 0]), m_bOnlyChildren=flag()),
            lambda: put(SEED, [since, long]), dict(restarts={"from": since, "after": long}), flag(0.1))


PAR, OWN = HEAP + 0xc0_0000, HEAP + 0xc1_0000
def parent_bank(count, cur):
    """The parent collection's particles."""
    u.mem_write(PAR, bytes(0x1000)); i32(PAR + 0x74, count); u.mem_write(OWN, bytes(49 * STEP))
    for a in range(49):
        rows = 3 if a in VEC else 1; u64(PAR + 0x2d8 + 8 * a, OWN + a * STEP); byte(PAR + 0x460 + a, 4 * rows)
        for p, v in enumerate(cur.get(a, [])):
            for r, x in enumerate(v if a in VEC else [v]): (i32 if a in INT else lambda t, y: put(t, [y]))(OWN + a * STEP + 4 * ((p // 4) * 4 * rows + r * 4 + p % 4), x)


def inherit(c, w):
    n, m = w["n"], R.choice([0, 1, 2, 5, 9, 9, 14]); out = R.choice([*SCALAR, 0, 6, 21, 22, 11, 14]); ids = R.sample(range(100, 900), m)
    cur = {11: ids}
    if out != 11: cur[out] = [value(out) for _ in range(m)]
    index = [R.randint(-1, m + 1) if flag(0.6) else -0x40800000 for _ in range(n)]
    w["cur"][33] = index; w["cur"][46] = [R.choice([-0x80000000, -0x31000000, 100]) if i < 0 or i >= m else R.choice([ids[i], ids[i], -0x80000000]) for i in index]
    w["cur"][33] = [i if 0 <= i < m or (g < 0) else 0 for i, g in zip(index, w["cur"][46])] if m else index
    bank(c, 0, w["cur"]); parent_bank(m, cur)
    f = dict(m_flScale=R.choice([lit(1), fin(ANY, -1, 2)]), m_nFieldOutput=out, m_nIncrement=R.choice([lit(1), lit(R.choice([0.25, 0.3, 0.75])), lit(3), fin(ANY, 0, 2)]), m_bSubSample=flag(), m_bRandomDistribution=flag(0.3), m_bReverse=flag(0.4),
             m_nMissingParentBehavior=R.randint(-1, 2), m_flInterpolation=R.choice([lit(1), lit(1), fin(ANY, -0.3, 1.4)]))
    return dict(f=f, before=lambda: u64(c.BASE + 0x28, PAR), parent=dict(count=m, cur=cur))


SPECS = dict(InheritFromParentParticlesV2=inherit,
             ChooseRandomChildrenInGroup=on_collections(choose), EnableChildrenFromParentParticleCount=on_collections(enable), RestartAfterDuration=on_collections(restart),
             SetChildControlPoints=onto_children, SetPerChildControlPoint=each_child, SetPerChildControlPointFromAttribute=each_child_from)

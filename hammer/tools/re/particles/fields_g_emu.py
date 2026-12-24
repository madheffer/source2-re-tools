"""fields_emu.py for the shapes, the neighbour cull and the repulsion."""
from fields_f_emu import *
CASES.clear()
KID = HEAP + 0x92_0000
SETS = ("PARTICLE_TRACE_SET_ALL", "PARTICLE_TRACE_SET_STATIC", "PARTICLE_TRACE_SET_STATIC_AND_KEYFRAMED", "PARTICLE_TRACE_SET_DYNAMIC")
METHODS = ("PARTICLE_SET_REPLACE_VALUE", "PARTICLE_SET_SCALE_INITIAL_VALUE", "PARTICLE_SET_ADD_TO_INITIAL_VALUE", "PARTICLE_SET_RAMP_CURRENT_VALUE",
           "PARTICLE_SET_SCALE_CURRENT_VALUE", "PARTICLE_SET_ADD_TO_CURRENT_VALUE")
pick = lambda o, names: (lambda i: (i32(OBJ + o, i), names[i])[1])(R.randrange(len(names)))


for name in ("V_sinf", "V_cosf"): tier0(name, 1)


@case("CreateSpiralSphere", runs=(1, 2, 3))
def spiral(c, at, w):
    n = R.choice([1.0, 2.0, 5.5, 9.0, 40.0, 0.0])
    return dict(m_TransformInput=xf(0x1e8), m_flDensity=fix(0x250, n) if R.random() < 0.7 else fin(0x250), m_flInitialRadius=fin(0x3c8), m_flInitialSpeedMin=fin(0x540),
                m_flInitialSpeedMax=fin(0x6b8), m_bUseParticleCount=flag(0x830, 0.3)), [0, 2]


@case("CreateInEpitrochoid", runs=(1, 2, 3))
def epitrochoid(c, at, w):
    return dict(m_nComponent1=whole(0x1e8, R.choice([0, 0, 1, 2, -1, 3, -5])), m_nComponent2=whole(0x1ec, R.choice([1, 1, 0, 2, -1, 7])), m_TransformInput=xf(0x1f0), m_flParticleDensity=fin(0x258),
                m_flOffset=fin(0x3d0), m_flRadius1=fin(0x548), m_flRadius2=fin(0x6c0), m_bUseCount=flag(0x838), m_bUseLocalCoords=flag(0x839), m_bOffsetExistingPos=flag(0x83a)), [0, 2]


@case("DistanceToNeighborCull", keep=(1,))
def neighbour(c, at, w):
    a = R.choice([19, 19, 3, 7, 1, 9]); near = R.choice([0.0, 20.0, 80.0, 200.0])
    last = w["first"] + w["n"]; life = [F(R.choice([0.0, -1.0, 1.0, 2.5, 6.0])) for _ in range(last)]; w["cur"][1] = life; at[1] = c.attr(1, 1, life)
    return dict(m_flDistance=fix(0x1e8, near) if R.random() < 0.5 else fin(0x1e8), m_bIncludeRadii=flag(0x360), m_flLifespanOverlap=fix(0x368, R.choice([0.0, 0.0, 0.5, 1.0])) if R.random() < 0.5 else fin(0x368),
                m_nFieldModify=whole(0x4e0, a), m_flModify=fin(0x4e8), m_nSetMethod=pick(0x660, METHODS), m_bUseNeighbor=flag(0x664)), [1] if a in (1, 19) else [1, a], dict(all=1)


@case("InitialRepulsionVelocity")
def repulsion(c, at, w):
    cp = R.randint(-1, 3); byte(c.BASE + 0x944, 0); groups = [R.randint(0, 1) for _ in range(R.randint(0, 3))]; before = [r3(200) for _ in range(4)]
    for i, v in enumerate(before): put(c.CPS + 0xe0 * i + 0xc, v)
    u64(c.BASE + 0x20, KID if groups else 0)
    for i, g in enumerate(groups):
        k = KID + 0x3000 * i; u.mem_write(k, bytes(0x3000)); u64(k + 0x18, k + 0xa00); u64(k + 0xa00, k + 0xa10); i32(k + 0xa10 + 0x260, g); i32(k + 0x164, 9)
        u64(k + 0x168, k + 0xe00); u.mem_write(k + 0xe00, bytes(range(16))); u64(k + 0x170, k + 0x1000); u64(k + 0x30, k + 0x3000 if i + 1 < len(groups) else 0)
    to = R.choice([-1, 0, 3]); places = [[KID + 0x3000 * i + 0x1000 + 0xe0 * (to + j) for j in (0, 1)] for i in range(len(groups))] if to >= 0 else []
    after = lambda: dict(kidCps=[[list(struct.unpack("<3I", u.mem_read(a, 12))) for a in k] for k in places])
    return dict(m_nTraceSet=pick(0x268, SETS), m_vecOutputMin=triple(0x26c, r3(4)), m_vecOutputMax=triple(0x278, r3(9)), m_nControlPointNumber=whole(0x284, cp), m_bPerParticle=flag(0x288),
                m_bTranslate=flag(0x289), m_bProportional=flag(0x28a), m_flTraceLength=fl(0x28c, R.choice([64.0, uni(0, 300)])), m_bPerParticleTR=flag(0x290), m_bInherit=flag(0x291, 0.2),
                m_nChildCP=whole(0x294, to), m_nChildGroupID=whole(0x298, R.randint(0, 1))), [0, 2], dict(before=before, kids=groups, after=after)


if __name__ == "__main__": main()

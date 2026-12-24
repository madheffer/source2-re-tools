"""fields_emu.py for the ray-traced culling, the expressions and the lifespan by a trace."""
from fields_emu import *

NAMED = 5
hook_import(Q + 0x10 + 0x30, lambda uc: uc.reg_write(UC_X86_REG_RAX, NAMED))
NORMALS = [[0.0, 0.0, 1.0], [F(0.6), 0.0, F(0.8)]]


def ray(uc):
    """The query's vf 0x80: four rays (origins, directions), the ends; out: normals, hit numbers (+0x30), distances (+0x40)."""
    env, rays, sp = uc.reg_read(UC_X86_REG_RDX) & 0xffff_ffff, uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_RSP)
    ends, out = struct.unpack("<2Q", uc.mem_read(sp + 0x28, 16)); r = struct.unpack("<24I", uc.mem_read(rays, 96)); e = struct.unpack("<4I", uc.mem_read(ends, 16))
    for i in range(4):
        k = r[i] ^ r[8 + i] ^ r[12 + i] ^ r[16 + i] ^ r[20 + i] ^ e[i] ^ env
        for c, v in enumerate(NORMALS[k >> 2 & 1]): put(out + 0x10 * c + 4 * i, [v])
        i32(out + 0x30 + 4 * i, [-1, 0, 7, 1][k & 3]); put(out + 0x40 + 4 * i, [4.0 * (k >> 3 & 7)])


hook_import(Q + 0x10 + 0x80, ray)


@case("RtEnvCull", 0x1801590b0, 0x1801595f0, runs=(1, 2))
def rt_cull(c, at, w):
    for p in range(len(w["cur"][1])):
        w["cur"][1][p] = -1.0 if R.random() < 0.15 else uni(0, 4)
    at[1] = c.attr(1, 1, w["cur"][1])
    return dict(m_vecTestDir=triple(0x1e8, R.choice([[0.0, 0.0, 1.0], r3(1)])), m_vecTestNormal=triple(0x1f4, R.choice([[0.0] * 3, *NORMALS])), m_bUseVelocity=flag(0x200), m_bCullOnMiss=flag(0x201),
                m_bLifeAdjust=flag(0x202), m_nRTEnvCP=whole(0x284, R.choice([-1, 0, 2])), m_nComponent=whole(0x288, R.randint(0, 2))), [1], dict(env=NAMED)



def remap(o):
    """A CParticleRemapFloatInput: only its map is read."""
    kind = R.choice([0, 0, 1, 2, 5, 6, 7, 8, 9]); mode = R.randint(0, 1); v = [uni(-3, 3) for _ in range(9)]; cmp = R.choice([uni(-2, 2), 2.0]); rnd = R.randint(0, 2)
    i32(OBJ + o + 0x14, kind); i32(OBJ + o + 0xf8, mode); put(OBJ + o + 0xfc, v); i32(OBJ + o + 0x120, rnd); put(OBJ + o + 0x170, [cmp])
    names = ["m_flMultFactor", "m_flInput0", "m_flInput1", "m_flOutput0", "m_flOutput1", "m_flNotchedRangeMin", "m_flNotchedRangeMax", "m_flNotchedOutputOutside", "m_flNotchedOutputInside"]
    return dict(m_nMapType=kind, m_nInputMode=mode, m_nRoundType=rnd, m_flCompareValue=cmp, **dict(zip(names, v)))


def same(a, b, p):
    """Now and then the second input is the first one, or 0."""
    if R.random() < p: return dict(type=0, literal=R.choice([a["literal"] if a["type"] == 0 else 0.0, 0.0]))


@case("SetAttributeToScalarExpression")
def scalar_expression(c, at, w):
    out = R.choice([3, 3, 7, 10, 9, 0, 14, 33]); a, b = fin(0x1f0), fin(0x368); s = same(a, b, 0.3)
    if s: b.update(s); i32(OBJ + 0x368 + 0x10, 0); put(OBJ + 0x368 + 0x18, [b["literal"]])
    ints = out in INTS  # a whole number's bits are only right once: the store keeps it as a float
    return dict(m_nExpression=whole(0x1e8, R.randint(0, 10 if ints else 11)), m_flInput1=a, m_flInput2=b, m_flOutputRemap=remap(0x4e0), m_nOutputField=whole(0x658, out), m_nSetMethod=whole(0x65c, 0 if ints else R.randint(0, 5))), [out], dict(all=1)


@case("SetVectorAttributeToVectorExpression", 0x180168b70, 0x180169c60)
def vector_expression(c, at, w):
    out = R.choice([21, 21, 6, 0, 2, 15]); b = vin(0x8c8, R.random() < 0.15)
    return dict(m_nExpression=whole(0x1e8, R.randint(0, 8)), m_vInput1=vin(0x1f0), m_vInput2=b, m_flLerp=fin(0xfa0), m_nOutputField=whole(0x1118, out), m_nSetMethod=whole(0x111c, R.randint(0, 5)), m_bNormalizedOutput=flag(0x1120)), [out]


MA, CACHE = HEAP + 0x90_0000, HEAP + 0x91_0000  # g_pMemAlloc, whose vf 1 answers the one plane cache a case makes
u64(0x180467980, MA); u64(MA, MA + 0x10); u64(MA + 0x10, MA + 0x20)
hook_import(MA + 0x28, lambda uc: (uc.mem_write(CACHE, b"\xa5" * 0x21a0), uc.reg_write(UC_X86_REG_RAX, CACHE)))


@case("LifespanFromVelocity", 0x180154a60, 0x180155290, runs=(1, 1, 2))
def lifespan(c, at, w):
    u64(c.BASE + 0xc8, 0); cur = w["cur"]; m = len(cur[0]); near = R.random() < 0.5; put(OBJ + 0x1e8, [0.0])
    for p in range(m):
        if near: cur[0][p] = [F(100 + uni(-2, 2)) for _ in range(3)]; cur[2][p] = [F(v - uni(0.5, 0.6)) for v in cur[0][p]]
        elif w["n"] < 16 and R.random() < 0.2: cur[2][p] = cur[0][p][:]
        cur[1][p] = -1.0 if R.random() < 0.15 else uni(0, 4)
    at[0] = c.attr(0, 3, cur[0]); at[2] = c.attr(2, 3, cur[2]); at[1] = c.attr(1, 1, cur[1])
    off = R.choice([0.0, 0.0, uni(-10, 10)])
    return dict(m_vecComponentScale=triple(0x1e8, R.choice([[1.0] * 3, r3(2)])), m_flTraceOffset=fl(0x1f4, off), m_flMaxTraceLength=fl(0x1f8, R.choice([off, 128.0, uni(20, 1024), uni(20, 1024)])),
                m_flTraceTolerance=fl(0x1fc, R.choice([0.0, 2.0, 20.0, 64.0])), m_nMaxPlanes=whole(0x200, R.choice([0, 1, 2, 3, 8, 16, 60])), m_nTraceSet=whole(0x288, R.randint(0, 3)), m_bIncludeWater=flag(0x298)), [1]


if __name__ == "__main__": main()

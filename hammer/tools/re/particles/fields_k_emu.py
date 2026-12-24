"""fields_emu.py for the initializers that ask the query, or only fill in fields (PARTICLE_SIM.md 11.17)."""
from fields_j_emu import *
rgb = lambda: [R.randint(0, 255) for _ in range(4)]
col = lambda o, v: (u.mem_write(OBJ + o, bytes(v)), v)[1]
CASES.clear()
IMPULSES, DEFBIND, DEFOBJ = [], OBJS + 0xb000, OBJS + 0xb100
WATER = dict(on=False)


def impulse(uc):
    p = uc.reg_read(UC_X86_REG_RDX); w = struct.unpack("<12I", uc.mem_read(p, 48)); IMPULSES.append([*w[1:7], *struct.unpack("<2i", uc.mem_read(p + 0x28, 8))])


hook_import(Q + 0x10 + 0x208, impulse)


@case("CreateParticleImpulse")
def create_impulse(c, at, w):
    IMPULSES.clear()
    return dict(m_InputRadius=fin(0x1e8), m_InputMagnitude=fin(0x360), m_nFalloffFunction=whole(0x4d8, R.randint(0, 2)), m_InputFalloffExp=fin(0x4e0), m_nImpulseType=whole(0x658, R.choice([0, 1, 2, 4, 8, 16]))), [0], dict(after=lambda: dict(impulses=[*IMPULSES]))


@case("SkyVisCull")
def sky(c, at, w):
    for p in range(w["first"], w["first"] + w["n"]):
        if R.random() < 0.2: w["cur"][1][p] = -1.0
    c_attr(at[1], w["cur"][1])
    return dict(m_vecTestDir=vin(0x1e8), m_nTraceSet=whole(0x8c0, R.randint(0, 3)), m_bCullOnSky=flag(0x8c4)), [1]


def c_attr(p, vals):
    for i, v in enumerate(vals): put(p + 4 * i, [v])


def water(uc):
    """vf 0x260 of a tool scene (hammer 0x18146e390), for `on`: the box, the blocks' places and the lanes in water."""
    lo, hi = (struct.unpack("<3f", uc.mem_read(uc.reg_read(UC_X86_REG_RDX) + o, 12)) for o in (0, 12)); sp = uc.reg_read(UC_X86_REG_RSP)
    wet = WATER["on"] and not (lo[0] > 16384 or hi[0] < -16384 or lo[1] > 16384 or hi[1] < -16384 or lo[2] > 0 or hi[2] < -16384)
    at, to = (struct.unpack("<Q", uc.mem_read(sp + o, 8))[0] for o in (0x30, 0x40))
    if wet:
        for b in range(uc.reg_read(UC_X86_REG_R8) & 0xffffffff): put(to + 16 * b, [1.0 if 0 > z else 0.0 for z in struct.unpack("<4f", uc.mem_read(at + 48 * b + 32, 16))])
    uc.reg_write(UC_X86_REG_RAX, int(wet))


def bounds(uc): put(uc.reg_read(UC_X86_REG_RDX), WATER["def"][0]); put(uc.reg_read(UC_X86_REG_R8), WATER["def"][1])


hook_import(Q + 0x10 + 0x260, water); hook_import(DEFOBJ + 0x100 + 0xe0, bounds)


@case("CheckParticleForWater", runs=(1,))  # the port keeps whole numbers as floats: a second pass over raw bits would round
def check_water(c, at, w):
    u64(c.BASE, 0x1804d4530); u64(c.BASE + 0x18, DEFBIND); u64(DEFBIND, DEFOBJ); i32(DEFBIND + 0x20, 1); u64(DEFOBJ, DEFOBJ + 0x100)
    far = R.choice([0, 0, 0, 16300, -16300]); a = [F(uni(-60, 9) + (far if R.random() < 0.3 else 0)) for _ in range(3)]
    WATER.update(on=R.random() < 0.85, **{"def": [[F(uni(-10, 0)) for _ in range(3)], [F(uni(0, 10)) for _ in range(3)]]})
    box = [a, [F(x + uni(0, 99)) for x in a]] if R.random() < 0.5 else [[3.4028234663852886e38] * 3, [-3.4028234663852886e38] * 3]
    if R.random() < 0.1: box[1][R.randint(0, 2)] = -9e4
    put(c.BASE + 0x210, box[0]); put(c.BASE + 0x21c, box[1])
    out = OUT(0x360, 1)
    return dict(m_flRadius=fin(0x1e8), m_nFieldOutput=out, m_flOutputRemap=remap(0x368), m_nSetMethod=whole(0x4e0, R.randint(0, 5))), [out], dict(water=dict(on=WATER["on"], box=box, **{"def": WATER["def"]}))


def effect(cls, floats_, combo, name, colours=()):
    @case(cls)
    def make(c, at, w):
        d = {n: fl(o, R.choice([-1.0, 0.0, uni(-3, 9)])) for o, n in floats_.items()}
        d[name] = whole(combo, R.randint(-1, 5)); d.update({n: col(o, rgb()) for o, n in colours})
        return d, [0, 2, 3, 4, 5, 6, 7, 9, 10, 12, 13, 15, 16, 18, 20, 22]


SFX = "ColorWarpAmount NormalAmount MetalnessAmount RoughnessAmount SelfIllumAmount SScale SScrollX SScrollY SScrollZ SOffsetX SOffsetY SOffsetZ - SDetailAmount SDetailScale SDetailScrollX SDetailScrollY SDetailScrollZ SUseModelUVs EnvMapAmount".split()
SFX = {0x1e8 + 4 * i: "m_flSFX" + n for i, n in enumerate(SFX) if n != "-"}
effect("StatusEffectTf", SFX, 0x218, "m_nDetailCombo"); SFX = {o: n for o, n in SFX.items() if o != 0x234}
effect("StatusEffectCitadel", SFX, 0x218, "m_nDetailCombo")
STATUS = "Detail2Rotation Detail2Scale Detail2BlendFactor ColorWarpIntensity DiffuseWarpBlendToFull EnvMapIntensity AmbientScale - SpecularScale SpecularExponent SpecularExponentBlendToFull SpecularBlendToFull - RimLightScale ReflectionsTintByBaseBlendToNone MetalnessBlendToFull SelfIllumBlendToFull".split()
effect("StatusEffect", {0x1ec + 4 * i: "m_fl" + n for i, n in enumerate(STATUS) if n != "-"}, 0x1e8, "m_nDetail2Combo", ((0x208, "m_specularColor"), (0x21c, "m_rimLightColor")))

if __name__ == "__main__": main()

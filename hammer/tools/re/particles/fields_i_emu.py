"""fields_emu.py for the initializers of workshop systems (PARTICLE_SIM.md 11.15). What the host's query says about the boxes
of a model is the dlls' own code too: assetpreview.dll's tool scene and hammer.dll's map view run beside particles.dll,
each at an address of its own (their code is relative)."""
from fields_h_emu import *
import hitbox_world as W
CASES.clear()
TOOL, MAP, OBJS = 0x30_0000_0000, 0x40_0000_0000, HEAP + 0xf0_0000


def beside(name, at):
    pe = pefile.PE(os.path.join(H.BIN, name), fast_load=True); img = bytes(pe.get_memory_mapped_image())
    u.mem_map(at, (max(len(img), pe.OPTIONAL_HEADER.SizeOfImage) + 0xffff) & ~0xffff); u.mem_write(at, img)


beside("assetpreview_20261124.dll", TOOL); beside("hammer_20261124.dll", MAP)
u64(TOOL + 0x2f9a350, OBJS); u64(OBJS, OBJS + 0x10); u64(OBJS + 0x10 + 0x110, 0x1800b3cf0)  # the particle manager's random number
hook_import(TOOL + 0x9c6ae0, lambda uc: None); hook_import(MAP + 0x169d928, lambda uc: None)  # CUtlString::FreeMemoryBlock
u64(OBJS + 0x200 + 0xe0, 0x1800363a0)  # the collection's own vf 0xe0: a point's record
hook_import(SLOTS[b"?Set@CUtlString@@QEAAXPEBD@Z"], lambda uc: u64(uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX)))
hook_import(SLOTS[b"?FreeMemoryBlock@CUtlString@@AEAAXXZ"], lambda uc: None)
for name in ("V_sinf", "V_cosf"): tier0(name, 1)
hook_import(SLOTS[b"LoggingSystem_IsChannelEnabled"], lambda uc: W.ret(uc, 0))


def host(c, h):
    """A tool scene's answers, or the map view's."""
    u64(c.BASE, OBJS + 0x200); h["mapView"] = R.random() < 0.12
    for slot, tool, map_ in ((0x28, 0x6e7ff0, 0x7f25b0), (0x48, 0x6e9180, 0x7f31c0)): u64(Q + 0x10 + slot, MAP + map_ if h["mapView"] else TOOL + tool)


def boxed(c, w, at, cp, **k):
    """A point's model with particles around it."""
    h = W.model(c, w, cp, **k); host(c, h); kind = R.choice([0, 0, 0, 1, 2, 3])
    if h["rec"]: h["rec"]["kind"] = kind; i32(c.CPS + 0xe0 * cp + 0xc0, kind)
    if R.random() < 0.1: h["render"] = [*h.get("render", W.EMPTY)[:3], *h.get("render", W.EMPTY)[:3], *W.a_box()[6:]]; W.NOW["render"] = h["render"]  # bounds without a volume
    far = R.choice([15, 40, 40, 100]); w["cur"][0] = [r3(far) for _ in w["cur"][0]]; at[0] = c.attr(0, 3, w["cur"][0])
    return h


OUT = lambda o, d: whole(o, R.choice([d, d, d, 3, 9, 14, 4]))


def by_strength(cls):
    """A random initializer, a few times with an operator strength of its own (else +0x1b8 says there is none)."""
    def add(make):
        def made(c, at, w):
            fields, outs = make(c, at, w); s = R.choice([None, None, 1.0, 0.5, 0.0, uni(-2, 3)])
            if s is None: return fields, outs
            byte(OBJ + 0x1b8, 0); fix(8, s); i32(OBJ + 0x180, -1, -1)
            return fields, outs, dict(strength=s)
        case(cls)(made); return made
    return add


@by_strength("RandomTrailLength")
def trail(c, at, w):
    return dict(m_flMinLength=fl(0x1e8, uni(0, 3)), m_flMaxLength=fl(0x1ec, uni(0, 9)), m_flLengthRandExponent=fl(0x1f0, R.choice([1.0, 1.0, 2.0, 0.5, F(1.3), 0.0, -0.5, 25.0, 300.0, -300.0]))), [10]


EXPONENT = lambda o: fl(o, R.choice([1.0, 1.0, 2.0, 0.5, 0.0, -0.5, 25.0, 300.0, 300.0, -300.0]))


@by_strength("RandomLifeTime")
def life_time(c, at, w):
    return dict(m_fLifetimeMin=fl(0x1e8, uni(0, 3)), m_fLifetimeMax=fl(0x1ec, uni(0, 9)), m_fLifetimeRandExponent=EXPONENT(0x1f0)), [1]


@by_strength("RandomRadius")
def radius(c, at, w):
    return dict(m_flRadiusMin=fl(0x1e8, uni(0, 3)), m_flRadiusMax=fl(0x1ec, uni(0, 9)), m_flRadiusRandExponent=EXPONENT(0x1f0)), [3]


def rotation(out):
    def make(c, at, w):
        a = OUT(0x1e8, 4)
        return dict(m_nFieldOutput=a, m_flDegrees=fl(0x1ec, R.choice([0.0, uni(-90, 360)])), m_flDegreesMin=fl(0x1f0, R.choice([0.0, uni(-360, 90)])), m_flDegreesMax=fl(0x1f4, R.choice([360.0, uni(0, 720)])),
                    m_flRotationRandExponent=fl(0x1f8, R.choice([1.0, 1.0, 2.0, 0.5, F(1.3), 0.0, -0.5, 25.0, 300.0, -300.0])), m_bRandomlyFlipDirection=flag(0x1fc)), [out or a]
    return make


by_strength("RandomRotation")(rotation(0)); by_strength("RandomYaw")(rotation(12))


@case("DistanceCull", keep=(1,))
def distance(c, at, w):
    life = [F(R.choice([-1.0, 1.0, 2.5, 0.0])) for _ in w["cur"][0]]; w["cur"][1] = life; at[1] = c.attr(1, 1, life); cp = R.randint(-2, 3)
    return dict(m_nControlPoint=whole(0x1e8, cp), m_flDistance=fix(0x1f0, uni(0, 300)) if R.random() < 0.7 else fin(0x1f0), m_bCullInside=flag(0x368)), [1], dict(all=1)


@case("SetRigidAttachment", keep=(9, 12))
def rigid(c, at, w):
    return dict(m_nControlPointNumber=whole(0x1e8, R.randint(-1, 3)), m_nFieldInput=whole(0x1ec, R.choice([0, 0, 2, 21, 3])), m_nFieldOutput=whole(0x1f0, R.choice([2, 2, 0, 21, 15])), m_bLocalSpace=flag(0x1f4)), [0, 2, 15, 21]


@case("RemapInitialTransformDirectionToRotation", 0x180161560)
def direction(c, at, w):
    ver = R.choice([0, 3, 4, 6, 7, 14, 14]); i32(DEF + 8, ver); a = OUT(0x250, 12)
    return dict(m_TransformInput=xf(0x1e8), m_nFieldOutput=a, m_flOffsetRot=fl(0x254, R.choice([0.0, uni(-360, 360)])), m_nComponent=whole(0x258, R.randint(0, 2))), [a], dict(version=ver)


@case("CreatePhyllotaxis", runs=(1, 2, 3))
def phyllotaxis(c, at, w):
    s = R.randint(0, 3); w["cps"][s][0] = v = [F(R.uniform(-100, 900)) for _ in range(3)]; put(c.CPS + 0xe0 * s, v)
    return dict(m_nControlPointNumber=whole(0x1e8, R.randint(-1, 3)), m_nScaleCP=whole(0x1ec, R.choice([-1, s, s])), m_nComponent=whole(0x1f0, R.choice([0, 1, 2, -1, 3, -2])), m_fRadCentCore=fl(0x1f4, R.choice([0.0, uni(0, 30)])),
                m_fRadPerPoint=fl(0x1f8, R.choice([1.0, uni(-9, 9), uni(-9, 9), 0.0])), m_fRadPerPointTo=fl(0x1fc, R.choice([-1.0, -1.0, uni(-9, 9), uni(0, 9), 0.0])), m_fpointAngle=fl(0x200, R.choice([F(137.508), uni(-360, 360)])),
                m_fsizeOverall=fl(0x204, R.choice([-1.0, 60.0, 60.0, uni(-90, 90)])), m_fRadBias=fl(0x208, R.choice([0.5, uni(0, 1)])), m_fMinRad=fl(0x20c, R.choice([0.25, uni(0, 5)])), m_fDistBias=fl(0x210, R.choice([0.5, uni(0, 1)])),
                m_bUseLocalCoords=flag(0x214), m_bUseWithContEmit=flag(0x215, 0.2), m_bUseOrigRadius=flag(0x216)), [0, 2, 3]


@case("ModelCull", keep=(1,))
def model_cull(c, at, w):
    cp = R.randint(0, 3); h = boxed(c, w, at, cp, snapshots=0.4, now=0.4)
    return dict(m_nControlPointNumber=whole(0x1e8, cp - 5 if cp == 0 and R.random() < 0.3 else cp), m_bBoundBox=flag(0x1ec, 0.3), m_bCullOutside=flag(0x1ed), m_bUseBones=flag(0x1ee, 0.35), m_HitboxSetName=word(0x1ef, W.SET())), [1], dict(hit=h)


@case("SetHitboxToClosest", keep=(14, 15))
def closest(c, at, w):
    cp = R.randint(0, 3); h = boxed(c, w, at, cp, snapshots=0.3, now=0.4); unset = R.random() < 0.06
    for i in range(64): u.mem_write(c.CPS + 0xe0 * i + 0x90, struct.pack("<H", 1))
    if unset: u.mem_write(c.CPS + 0xe0 * cp + 0x90, bytes(2)); [h.pop(n, None) for n in ("up", "upSnap", "snap")]; W.NOW.pop("snap", None); u64(c.CPS + 0xe0 * cp + 0x78, 0); u64(c.CPS + 0xe0 * cp + 0x60, 0)
    return dict(m_nControlPointNumber=whole(0x1e8, -1 if R.random() < 0.04 else cp), m_nDesiredHitbox=whole(0x1ec, R.choice([-1, -1, -1, 0, 1, 3, 9])), m_vecHitBoxScale=lits(0x1f0, [1.0] * 3, [1.0] * 3, r3(2)), m_HitboxSetName=word(0x8c8, W.SET()),
                m_bUseBones=flag(0x948, 0.35), m_bUseClosestPointOnHitbox=flag(0x949, 0.7), m_nTestType=pick(0x94c, ("PARTICLE_CLOSEST_TYPE_BOX", "PARTICLE_CLOSEST_TYPE_CAPSULE", "PARTICLE_CLOSEST_TYPE_HYBRID")),
                m_flHybridRatio=fix(0x950, R.choice([0.5, uni(0, 1), uni(-1, 2)])), m_bUpdatePosition=flag(0xac8)), [0, 2, 14, 15], dict(hit=h, unset=unset, mask=R.choice([(1 << 49) - 1] * 4 + [1, 1 << 14 | 1, 1 << 15 | 1]))


# ---- sequences by name: a model is a handle, its table answers for the lookup 0x18037dfa0
MODELS = ("models/a.vmdl", "models/b.vmdl"); NAMES = ("Idle", "run", "WALK", "attack_1", "attack_2", "", "gone", "Fall")
TABLES, HANDLE = {}, lambda i: OBJS + 0x1000 + 0x40 * i


def look_up(uc):
    model, out, name = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8)); s = bytes(uc.mem_read(name, 32)).split(b"\0")[0].decode().lower()
    l = [x.lower() for x in TABLES[MODELS[(model - OBJS - 0x1_0000) >> 12]]]; i32(out, l.index(s) if s in l else -1); W.ret(uc, out)


stub(0x18037dfa0, look_up)
def first_model(uc): r, out = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX); uc.mem_write(out, bytes(uc.mem_read(r + 8, 8))); W.ret(uc, out)
hook_import(OBJS + 0x400 + 0x1d0, first_model)
for i in range(2): u64(HANDLE(i), OBJS + 0x1_0000 + 0x1000 * i)


def named(c, flag_at):
    """m_hModel, m_names and the renderers whose first model may stand in."""
    TABLES.clear(); TABLES.update({m: R.sample(NAMES[:5] + NAMES[7:], R.randint(1, 6)) for m in MODELS}); model = R.choice([-1, 0, 0, 1])
    names = [R.choice(NAMES) for _ in range(R.choice([0, 1, 2, 3, 5, 8, 8, 70]))]; at = OBJS + 0x4000; text = at + 0x400; u64(OBJ + 0x1e8, HANDLE(model) if model >= 0 else 0); i32(OBJ + 0x1f0, len(names)); u64(OBJ + 0x1f8, at)
    for i, s in enumerate(names): u64(at + 8 * i, text + 32 * i if s or R.random() < 0.5 else 0); u.mem_write(text + 32 * i, s.encode() + b"\0")
    rows = [R.choice([-2, -1, 0, 1]) for _ in range(R.randint(0, 3))]; i32(DEF + 0xa0, len(rows)); u64(DEF + 0xa8, OBJS + 0x3000)
    for i, m in enumerate(rows): r = OBJS + 0x3100 + 0x20 * i; u64(OBJS + 0x3000 + 8 * i, r); u64(r, OBJS + 0x400); u64(r + 8, HANDLE(m) if m >= 0 else 0)
    renderers = [["C_OP_RenderSprites", ""] if m == -2 else ["C_OP_RenderModels", MODELS[m] if m >= 0 else ""] for m in rows]
    return dict(m_hModel=MODELS[model] if model >= 0 else "", m_names=names, m_bModelFromRenderer=flag(flag_at)), dict(sequences={k: v[:] for k, v in TABLES.items()}, renderers=renderers)


@case("RandomNamedModelSequence", runs=(1, 2, 3))
def random_named(c, at, w):
    f, extra = named(c, 0x20a); a = OUT(0x20c, 9)
    return dict(f, m_bShuffle=flag(0x208), m_bLinear=flag(0x209), m_nFieldOutput=a), [a], extra


@case("RemapNamedModelSequenceToScalar", keep=(9, 14, 3, 7, 16, 11))
def remap_named(c, at, w):
    f, extra = named(c, 0x22c); values = [uni(-1, 3) for _ in range(R.choice([len(f["m_names"]), len(f["m_names"]), 0, 2]))]; i32(OBJ + 0x208, len(values)); u64(OBJ + 0x210, OBJS + 0x8000); put(OBJS + 0x8000, values or [0.0]); a = R.choice([3, 3, 7, 16, 14, 4])
    i = R.choice([9, 9, 9, 14]); last = w["first"] + w["n"]; v = [R.choice([-3, -1, 0, 0, 1, 1, 2, 3, 4, 5, 9]) for _ in range(last)]; w["cur"][i] = v if i == 14 else [F(x + R.choice([0.0, 0.0, 0.5])) for x in v]
    at[i] = c.attr(i, 1, w["cur"][i]); i == 14 and i32(at[i], *v)
    return dict(f, m_values=values, m_nFieldInput=whole(0x220, i), m_nFieldOutput=whole(0x224, a), m_nSetMethod=pick(0x228, METHODS)), [a], extra


METHODS = ("PARTICLE_SET_REPLACE_VALUE", "PARTICLE_SET_SCALE_INITIAL_VALUE", "PARTICLE_SET_ADD_TO_INITIAL_VALUE", "PARTICLE_SET_RAMP_CURRENT_VALUE",
           "PARTICLE_SET_SCALE_CURRENT_VALUE", "PARTICLE_SET_ADD_TO_CURRENT_VALUE")

if __name__ == "__main__": main()

"""fields_emu.py for the initializers that name a model's parts, and the last ones on a point's hitboxes (PARTICLE_SIM.md 11.17)."""
from fields_i_emu import *
from fields_e_emu import remap
import view_world as view
CASES.clear()
PARTS = ("body_@0", "Body_@1", "head_#&bare_@0", "head_#&helmet_@1", "legs", "arms_@0", "HEAD_@2"); WANTED = ("body", "HEAD", "legs", "arms", "gone", "", "body_@1", "HEAD_#&BARE_@0", "legs", "arms_@0", "body_@0")
hook_import(Q + 0x10 + 0xb8, lambda uc: (i32(uc.reg_read(UC_X86_REG_RDX), -1), W.ret(uc, uc.reg_read(UC_X86_REG_RDX))))  # no activity is known


def hash_of(s): u.mem_write(OBJS + 0x9000, s.encode() + b"\0"); return call(0x1800355f0, OBJS + 0x9000, len(s), 0x31415926) & 0xffffffff


def parts():
    """The models' mesh groups, and the body groups made of them."""
    out = {}
    for i, m in enumerate(MODELS):
        l = R.sample(PARTS, R.randint(0, 7)); l = l + [f"g{j}" for j in range(R.choice([0, 0, 29, 62]))] + (["legs"] if R.random() < 0.3 else []); out[m] = l; at = OBJS + 0x1_0000 + 0x1000 * i
        hashes = [hash_of(s) for s in l]; bodies = list(dict.fromkeys(s.lower().split("_#&")[0].split("_@")[0] for s in l))
        i32(at + 0x268, len(l)); u64(at + 0x270, at + 0x400); u.mem_write(at + 0x400, struct.pack(f"<{len(l)}I", *hashes)); i32(at + 0x280, len(bodies)); u64(at + 0x288, OBJS + 0x2_0000 + 0x4000 * i)
        for j, s in enumerate(bodies): u.mem_write(OBJS + 0x2_0000 + 0x4000 * i + 0x50 * j, struct.pack("<I", hash_of(s)))
    return out


def renamed(f, offset):
    """m_names with the names a model's parts go by."""
    n = len(f["m_names"]); f["m_names"] = [R.choice(WANTED) for _ in range(n)]
    for i, s in enumerate(f["m_names"]): u64(OBJS + 0x4000 + 8 * i, offset + 32 * i if s or R.random() < 0.5 else 0); u.mem_write(offset + 32 * i, s.encode() + b"\0")


def named_part(cls, make):
    @case(cls, runs=(1, 2, 3) if "Random" in cls else (1, 2), keep=(9, 14, 3, 7, 16, 11))
    def run(c, at, w):
        f, outs, extra = make(c, at, w); renamed(f, OBJS + 0x4400); g = parts()
        if "m_nFieldInput" in f:
            i = f["m_nFieldInput"]; last = w["first"] + w["n"]; v = [R.choice([-3, -1, 0, 0, 1, 1, 2, 3, 4, 5, 8, 64]) for _ in range(last)]; w["cur"][i] = v if i == 14 else [F(x) for x in v]
            at[i] = c.attr(i, 1, w["cur"][i]); i == 14 and i32(at[i], *v)
        return f, outs, dict(extra, groups=g)


for part in ("BodyPart", "MeshGroup"): named_part("RandomNamedModel" + part, random_named); named_part(f"RemapNamedModel{part}ToScalar", remap_named)


def count_named(part):
    @case(f"RemapParticleCountToNamedModel{part}Scalar", runs=(1, 2, 3), keep=(3, 7, 9, 14, 16))
    def run(c, at, w):
        f, extra = named(c, 0x230); u64(OBJ + 0x218, struct.unpack("<Q", u.mem_read(OBJ + 0x1e8, 8))[0]); f.pop("m_names"); g = parts(); a = OUT(0x1e8, 3); two = [R.choice(NAMES if part == "Sequence" else WANTED) for _ in range(2)]
        for i, s in enumerate(two): p = OBJS + 0x4000 + 0x40 * i; u.mem_write(p, s.encode() + b"\0"); u64(OBJ + 0x220 + 8 * i, p if s or R.random() < 0.5 else 0)
        lo = R.randint(-2, 9)
        return dict(f, m_outputMinName=two[0], m_outputMaxName=two[1], m_nFieldOutput=a, m_nInputMin=whole(0x1ec, lo), m_nInputMax=whole(0x1f0, lo + R.choice([0, 1, 5, 20, -3])), m_nScaleControlPoint=whole(0x1f4, R.choice([-1, -1, 0, 2])),
                    m_nScaleControlPointField=whole(0x1f8, R.randint(-1, 2)), m_flOutputMin=fl(0x1fc, uni(-2, 2)), m_flOutputMax=fl(0x200, uni(-2, 5)), m_nSetMethod=pick(0x204, METHODS), m_bActiveRange=flag(0x208, 0.3),
                    m_bInvert=flag(0x209, 0.3), m_bWrap=flag(0x20a), m_flRemapBias=fl(0x20c, R.choice([0.5, 0.5, uni(0.05, 0.95)]))), [a], dict(extra, groups=g)


for part in ("Sequence", "BodyPart", "MeshGroup", "Element"): count_named(part)


@case("RandomModelSequence")
def model_sequence(c, at, w):
    _, extra = named(c, 0x700); m = R.choice([-1, 0, 0, 1]); u64(OBJ + 0x3e8, HANDLE(m) if m >= 0 else 0)
    return dict(m_ActivityName=word(0x1e8, R.choice(["", "", "ACT_IDLE"])), m_SequenceName=word(0x2e8, R.choice(["", *NAMES])), m_hModel=MODELS[m] if m >= 0 else ""), [13], extra


@case("SetHitboxToModel", keep=(14, 15), runs=(1, 1, 2))
def to_model(c, at, w):
    cp = R.randint(0, 3); h = W.model(c, w, cp, snapshots=0.3, now=0.35); keep = flag(0x8dc, 0.4)
    if keep: last = w["first"] + w["n"]; v = [R.choice([-1, 0, 1, 2, 5]) for _ in range(last)]; w["cur"][14] = v; i32(at[14], *v)
    return dict(m_nControlPointNumber=whole(0x1e8, cp), m_nForceInModel=whole(0x1ec, R.choice([0, 0, 1, 1, 3, 9])), m_bEvenDistribution=flag(0x1f0), m_nDesiredHitbox=whole(0x1f4, R.choice([-1, -1, -1, 0, 1, 2, 7])), m_bMaintainHitbox=keep,
                m_vecHitBoxScale=lits(0x1f8, [1.0] * 3, [1.0] * 3, r3(2)), m_vecDirectionBias=triple(0x8d0, R.choice([[0.0] * 3, [0.0] * 3, [0.0, 0.0, 1.0], r3(1)])), m_bUseBones=flag(0x8dd, 0.3), m_HitboxSetName=word(0x8de, W.SET()),
                m_flShellSize=fix(0x960, R.choice([1.0, 1.0, 0.0, uni(0, 1)]))), [0, 2, 14, 15], dict(before=slot(c, w, (0x1f8,), (0x960,)), hit=h, mask=R.choice([(1 << 49) - 1] * 4 + [1, 1 << 14 | 1, 1 << 15 | 1]))


@case("InitialVelocityFromHitbox", 0x18013fec0, keep=(14, 15))
def from_hitbox(c, at, w):
    cp = R.randint(0, 3); h = W.model(c, w, cp, snapshots=0.3, now=0.6); last = w["first"] + w["n"]; v = [R.choice([-1, 0, 0, 1, 1, 2, 3, 5, 9]) for _ in range(last)]; w["cur"][14] = v; i32(at[14], *v)
    return dict(m_flVelocityMin=fl(0x1e8, uni(-90, 90)), m_flVelocityMax=fl(0x1ec, uni(-90, 200)), m_nControlPointNumber=whole(0x1f0, cp - 5 if cp == 0 and R.random() < 0.3 else cp), m_HitboxSetName=word(0x1f4, W.SET()), m_bUseBones=flag(0x274, 0.3)), [0, 2, 14, 15], dict(hit=h)


u64(0x180655a30, OBJS + 0x9100); u64(OBJS + 0x9100, OBJS + 0x9110); hook_import(OBJS + 0x9110 + 0xb0, lambda uc: W.ret(uc, 1)); hook_import(SLOTS[b"Warning"], lambda uc: None)
u64(0x180467980, OBJS + 0x9300); u64(OBJS + 0x9300, OBJS + 0x9310); u64(OBJS + 0x9310, OBJS + 0x9320); hook_import(OBJS + 0x9320 + 0x18, lambda uc: None)  # g_pMemAlloc's Free


@case("InitFromVectorFieldSnapshot", runs=(1, 2))
def field(c, at, w):
    """The point's snapshot, one row of points with positions, velocities and weights."""
    cp = R.randint(0, 3); n = R.choice([0, 1, 1, 2, 3, 5, 9]); s = W.COLS + 0x10; u.mem_write(W.COLS, bytes(0x2000)); u64(W.COLS, s); i32(s + 0xc, int(n > 0), int(n > 0)); i32(s + 0x9e0, n); i32(s + 0x9e8, *[-1] * 49)
    f = {a: [r3(60) for _ in range(n)] for a in (0, 2)}; f[30] = [[R.choice([0.0, F(1e-4), uni(0, 3), uni(0, 3), uni(-1, 1)]), uni(-2, 2), R.choice([0.0, 1.0, uni(-3, 3)])] for _ in range(n)]
    for j, (a, v) in enumerate(f.items()):
        col = W.COLS + 0x1000 + 0x200 * j; u64(s + 0x28 + 8 * j, col); u64(s + 0x3a8 + 8 * j, 12); u64(s + 0x4a8 + 8 * j, 0x40); u64(s + 0x5a8 + 8 * j, 0x40); i32(s + 0x9e8 + 4 * a, j); i32(s + 0x128 + 4 * j, 1)
        for p, x in enumerate(v):
            for k in range(3): put(col + p // 4 * 48 + k * 16 + p % 4 * 4, [x[k]])
    u64(c.CPS + 0xe0 * cp + 0x78, W.COLS if n or R.random() < 0.5 else 0)
    if R.random() < 0.1: w["prevDt"] = 0.0; put(c.BASE + 0x68, [0.0])
    return dict(m_nControlPointNumber=whole(0x1e8, cp), m_nLocalSpaceCP=whole(0x1ec, R.randint(0, 3)), m_nWeightUpdateCP=whole(0x1f0, 2), m_bUseVerticalVelocity=flag(0x1f4), m_vecScale=vin(0x1f8)), [0, 2, 30], dict(hit=dict(cp=cp, rec=None, may=[True] * 3, snap=dict(count=n, fields=f)))


tier0("V_acosf", 1)
view.install(Q)


@case("ScreenSpacePositionOfTarget", runs=(1,))
def screen_target(c, at, w):
    u64(c.BASE + 0x18, view.DEFS)
    view.VIEW[0] = v = view.camera() if R.random() < 0.9 else None; a = vin(0x1e8)
    if R.random() < 0.15 and v: a.update(type=0, literal=list(v["origin"])); i32(OBJ + 0x1e8 + 0x10, 0); put(OBJ + 0x1e8 + 0x14, v["origin"])
    on = flag(0x8c0, 0.7); out = whole(0x8c4, R.choice([7, 7, 3, 16, 10, -1]))
    return dict(m_vecTargetPosition=a, m_bOututBehindness=on, m_nBehindFieldOutput=out, m_flBehindOutputRemap=remap(0x8c8)), [0] + ([out] if on and out >= 0 else []), dict(view=v)


if __name__ == "__main__": main()

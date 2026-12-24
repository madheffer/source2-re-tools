"""The operators on a control point's model for op2_emu.py (python op2_emu.py out.json rounds seed "" hitbox_cases); what is on the
point: hitbox_world.py. op2_emu.py runs their vf 0x110."""
from op2_emu import *
from op2_emu import R, F, r3
from op2_emu import once, lit, fin, vin, vonce
import hitbox_world as W
from op2_cases import between, flag

MODEL = lambda cp: {"m_nType": R.choice(["PM_TYPE_CONTROL_POINT"] * 14 + ["PM_TYPE_INVALID"]), "m_nControlPoint": cp}


def lock(c, w):
    cp, n = R.randint(0, 3), w["n"]; h = W.model(c, w, cp, snapshots=0.3, now=0.35)
    top = R.choice([1, 3, 5, 5]); idx = [R.choice([-1, 0x7fff, 9]) if flag(0.15) else R.randrange(top) for _ in range(n)]
    rel = [[F(R.uniform(0, 1)) for _ in range(3)] for _ in range(n)]
    if flag(0.6): idx = [i if 0 <= i < 5 else 0 for i in idx]  # every block has something to do
    idx = [max(0, i) for i in idx] if 14 in h.get("snap", {}).get("fields", {}) or h["rec"] and h["rec"]["named"] else idx  # the dll reads in front of the boxes
    w["cur"][14], w["cur"][15] = idx, rel; bank_some(c, w, (14, 15))
    if flag(0.5): put(c.CPS + 0xe0 * R.randint(0, 3) + 0xc, r3(200))
    near = flag(0.7)
    if near:
        for i in range(4): p = [F(x + y) for x, y in zip(w["cps"][i][0], r3(3))]; w["cps"][i][7] = p; put(c.CPS + 0xe0 * i + 0xc, p)
    else:
        for i in range(4): put(c.CPS + 0xe0 * i + 0xc, w["cps"][i][7])
    f = dict(m_modelInput=MODEL(cp), m_transformInput=tin((2, 2, 2, 0)), m_flLifeTimeFadeStart=R.choice([0.0, 0.0, between(0, 3)]), m_flLifeTimeFadeEnd=R.choice([0.0, 0.0, between(1, 6), between(1, 6)]),
             m_flJumpThreshold=R.choice([100.0, 100.0, 0.0, between(0, 9)]), m_flPrevPosScale=R.choice([1.0, 1.0, 0.0, between(-1, 2)]), m_HitboxSetName=W.SET(), m_bRigid=flag(0.3), m_bUseBones=flag(0.3),
             m_nFieldOutput=R.choice([0, 0, 0, 0, 17]), m_nFieldOutputPrev=R.choice([2, 2, 2, 2, 19, 17]), m_nRotationSetType=R.randint(0, 2), m_bRigidRotationLock=flag(), m_vecRotation=vin(180), m_flRotLerp=R.choice([lit(1.0), fin(lo=0, hi=1)]))
    return dict(f=f, hit=h)


def bank_some(c, w, attrs):
    """Attributes set after the collection was made."""
    for a in attrs:
        c.next = AREA + a * STEP; c.attr(47, 3 if a in VEC else 1, w["cur"][a] if a not in INT else [0.0] * w["n"])
        if a in INT: O.i32(AREA + a * STEP, *[0] * w["n"]); O.i32(AREA + a * STEP, *w["cur"][a])
    u64(c.BASE + 0x2d8 + 8 * 47, AREA + 47 * STEP); byte(c.BASE + 0x460 + 47, 4)


def volume(c, w):
    cp = R.randint(0, 3); h = W.model(c, w, cp, snapshots=0.6, ancestors=0); b = [*W.a_box()[:6]]
    if flag(0.7): h["bounds"] = b
    h["hull"] = R.choice([0.0, 0.0, between(0, 9000)]); h["model"] = flag(0.35); W.NOW.update(h)
    def before():
        if h["model"]: m = W.KEEP + 0x800; u64(m, m + 0x40); O.i32(m + 0x20, 1); u64(c.CPS + 0xe0 * cp + 0x88, m)
    to, top = R.choice([0, 1, 5, 5, 5, -1]), R.choice([-1, 6, 6, 2])
    return dict(before=before, hit=h, f=dict(m_nBBoxType=R.choice(["BBOX_VOLUME", "BBOX_VOLUME", "BBOX_DIMENSIONS", "BBOX_MINS_MAXS", "BBOX_RADIUS", "BBOX_SURFACE_AREA", "BBOX_SURFACE_AREA"]),
        m_nInControlPointNumber=cp, m_nOutControlPointNumber=to, m_nOutControlPointMaxNumber=top, m_nField=R.randint(-1, 3), m_flInputMin=R.choice([0.0, between(0, 40)]), m_flInputMax=R.choice([128.0, between(0, 9000), 0.0]),
        m_flOutputMin=between(-9, 9), m_flOutputMax=between(-9, 99), m_bBBoxOnly=flag(), m_bCubeRoot=flag()))


two = lambda uc: (lambda b: W.bounds(uc, uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8), b))(W.NOW.get("bounds", W.EMPTY))
W.stub(0x18037d660, two); W.stub(0x18037d5a0, two); W.stub(0x18037d870, lambda uc: set_xmm_f(0, W.NOW["hull"]))


def points(c, w):
    B = c.BASE; n = w["n"]; models = PTRS = W.KEEP + 0x1000; marks = [R.randint(1, 9) for _ in range(n)]
    for i, m in enumerate(marks): v = PTRS + 0x800 + 0x40 * m; u64(PTRS + 8 * i, v); u64(v, PTRS + 0x700)
    for i in range(64): u.mem_write(c.CPS + 0xe0 * i + 0x60, bytes(0x18))
    kids = [dict(group=0, at=r3(50)) for _ in range(R.randint(0, 2))]
    def before(): u64(B + 0x3a0, PTRS)
    def after():
        out = []
        for b in [B] + [KIDS + 0x6000 * i for i in range(len(kids))]:
            at = struct.unpack("<Q", u.mem_read(b + 0x170, 8))[0]
            for i in range(64):
                on, m, i11 = struct.unpack("<QQi", u.mem_read(at + 0xe0 * i + 0x60, 20))
                if on or m: out.append([0 if b == B else (b - KIDS) // 0x6000 + 1, i, on == B, (m - PTRS - 0x800) // 0x40, i11])
        return dict(objects=out)
    return dict(before=before, after=after, kids=kids, marks=marks, f=dict(m_HitboxSetName="default", m_AttachmentName=R.choice(["", "muzzle"]), m_nFirstControlPoint=R.choice([-3, 0, 1, 4, 60, 63, 70]), m_nNumControlPoints=R.choice([0, 1, 1, 3, 8, 40]),
                m_nFirstSourcePoint=R.choice([0, 0, 1, 5, 30]), m_bSkin=flag(), m_bAttachment=flag(0.3)))


for i in range(16): hook_import(W.KEEP + 0x1000 + 0x700 + 8 * i, lambda uc: None) if i * 8 != 0xd0 else None
hook_import(W.KEEP + 0x1000 + 0x700 + 0xd0, lambda uc: None)
SPECS = {"LockToBone": lock, "RemapModelVolumetoCP": volume, "SetControlPointsToModelParticles": points}

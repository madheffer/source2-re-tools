"""fields_emu.py for the initializers on a control point's model; what is on the point: hitbox_world.py."""
from fields_f_emu import *
import hitbox_world as W
CASES.clear()
pick = lambda o, names: (lambda i: (i32(OBJ + o, i), names[i])[1])(R.randrange(len(names)))
word = lambda o, s: (u.mem_write(OBJ + o, s.encode() + b"\0"), s)[1]
NO = dict(type=0, literal=0.0, rmode=0)  # in place of what a literal vector does not read
lits = lambda o, *v: vin(o) if R.random() < 0.3 else (lambda f, x: (i32(OBJ + o + 0x10, 0), put(OBJ + o + 0x14, x), f.update(type=0, literal=x, comps=[NO] * 3, interp=NO), f)[3])(vin(o, True), R.choice(v))


def slot(c, w, vecs, floats):
    """The inputs' seeds behind the class' own state, as 0x1800ac850 lays them out: its vf 0x58 clears the first 0x100 bytes."""
    i32(SEED + 0x180, 1234)
    for o in [v + x for v in vecs for x in (0xa8, 0x220, 0x398, 0x510)] + list(floats): i32(OBJ + o + 0x88, 0x180)
    return number_run(c, w)


def number_run(c, w):
    """The points a step ago and the particles emitted before."""
    before = [r3(200) for _ in range(4)]
    for i, v in enumerate(before): put(c.CPS + 0xe0 * i + 0xc, v)
    return before


@case("CreateOnModel", runs=(1, 1, 2))
def on_model(c, at, w):
    cp = R.randint(0, 3); h = W.model(c, w, cp, snapshots=0.3, now=0.35); kind = R.choice([3] * 12 + [0]); i32(OBJ + 0x1e8 + 0x10, kind); i32(OBJ + 0x1e8 + 0x58, cp)
    return dict(m_modelInput=dict(m_nType=kind, m_nControlPoint=cp), m_transformInput=xf(0x248), m_nForceInModel=whole(0x2b0, R.choice([0, 0, 1, 1, 3, 9])), m_bScaleToVolume=flag(0x2b4), m_bEvenDistribution=flag(0x2b5),
                m_nDesiredHitbox=fix(0x2b8, R.choice([-1.0, -1.0, -1.0, 0.0, 1.0, 2.0, 7.0])), m_nHitboxValueFromControlPointIndex=whole(0x430, R.choice([-1, -1, -1, -1, 0, 2])),
                m_vecHitBoxScale=lits(0x438, [1.0] * 3, [1.0] * 3, r3(2)), m_flBoneVelocity=fl(0xb10, R.choice([0.0, 1.0, uni(-2, 2)])), m_flMaxBoneVelocity=fl(0xb14, R.choice([0.0, 0.0, uni(0, 300)])),
                m_vecDirectionBias=lits(0xb18, [0.0] * 3, [0.0] * 3, [0.0, 0.0, 1.0], r3(1)), m_HitboxSetName=word(0x11f0, W.SET()), m_bLocalCoords=flag(0x1270), m_bUseBones=flag(0x1271, 0.3), m_bUseMesh=flag(0x1272, 0.15),
                m_flShellSize=fix(0x1278, R.choice([1.0, 1.0, 0.0, uni(0, 1)]))), [0, 2, 14, 15], dict(before=slot(c, w, (0x438, 0xb18), (0x2b8, 0x1278)), hit=h, mask=R.choice([(1 << 49) - 1] * 4 + [1, 5, 1 << 14 | 1]))


@case("CreateOnModelAtHeight", runs=(1, 1, 2))
def at_height(c, at, w):
    cp = R.randint(0, 3); h = W.model(c, w, cp, snapshots=0.3, now=0.35); h["water"] = W.NOW["water"] = uni(-60, 60)
    if R.random() < 0.8:  # the point near its boxes
        for i in range(4): w["cps"][i][0] = r3(30); put(c.CPS + 0xe0 * i, w["cps"][i][0])
    wet = flag(0x1f4, 0.3); over = whole(0x1f0, R.choice([-1, -1, 0, 3])); mids = [b[8] for l in (h["rec"] and h["rec"]["boxes"], h.get("hitboxes"), h.get("bones"), h.get("snap") and [[0] * 6 + v for v in h["snap"]["fields"][0]]) if l for b in l]
    if mids and R.random() < 0.85:  # a height some box is likely to reach
        z = F(R.choice(mids) + uni(0, 9))
        if wet: h["water"] = W.NOW["water"] = z
        else: i = over if over >= 0 else cp; w["cps"][i][0][2] = z; put(c.CPS + 0xe0 * i + 8, [z])
    return dict(m_bUseBones=flag(0x1e8, 0.3), m_bForceZ=flag(0x1e9), m_nControlPointNumber=whole(0x1ec, cp), m_nHeightCP=over, m_bUseWaterHeight=wet, m_flDesiredHeight=fix(0x1f8, R.choice([0.0, 0.0, uni(-9, 9), uni(-30, 60)])),
                m_vecHitBoxScale=lits(0x370, [1.0] * 3, [1.0] * 3, r3(2)), m_vecDirectionBias=lits(0xa48, [0.0] * 3, [0.0, 0.0, 1.0], r3(1), r3(1)), m_nBiasType=pick(0x1120, ("PARTICLE_HITBOX_BIAS_ENTITY", "PARTICLE_HITBOX_BIAS_HITBOX")),
                m_bLocalCoords=flag(0x1124), m_bPreferMovingBoxes=flag(0x1125), m_HitboxSetName=word(0x1126, W.SET()), m_flHitboxVelocityScale=fix(0x11a8, R.choice([0.0, 1.0, uni(-2, 2)])),
                m_flMaxBoneVelocity=fix(0x1320, R.choice([0.0, 0.0, uni(0, 300)]))), [0, 1, 2, 14, 15], dict(before=number_run(c, w), hit=h, mask=R.choice([(1 << 49) - 1] * 4 + [3, 7]))


if __name__ == "__main__": main()

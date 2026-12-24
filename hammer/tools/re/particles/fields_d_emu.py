"""fields_emu.py for the path taken step by step, the count remap, the velocities from a point and the lit colour."""
from fields_emu import *
from attr_emu import light

LIT_VEC = 0x14


@case("VelocityFromCP")
def velocity_from_cp(c, at, w):
    return dict(m_velocityInput=vin(0x1e8), m_transformInput=xf(0x8c0, (0, 0, 2, 2, 3)), m_flVelocityScale=fl(0x928, uni(-2, 3)), m_bDirectionOnly=flag(0x92c)), [2]


@case("RemapParticleCountToScalar", runs=(1, 2))
def count_to_scalar(c, at, w):
    out = R.choice([3, 3, 7, 16, 9, 0, 14, 33]); lo = R.randint(-3, 12)
    return dict(m_nFieldOutput=whole(0x1e8, out), m_nInputMin=whole(0x1ec, lo), m_nInputMax=whole(0x1f0, R.choice([lo, lo + R.randint(-4, 30), 10])), m_nScaleControlPoint=whole(0x1f4, R.choice([-1, -1, 0, 1, 2, 3])),
                m_nScaleControlPointField=whole(0x1f8, R.choice([-1, 0, 1, 2, 7])), m_flOutputMin=fl(0x1fc, uni(-3, 5)), m_flOutputMax=fl(0x200, uni(-3, 9)), m_nSetMethod=whole(0x204, R.randint(0, 5)),
                m_bActiveRange=flag(0x208), m_bInvert=flag(0x209, 0.3), m_bWrap=flag(0x20a), m_flRemapBias=fl(0x20c, R.choice([0.5, uni(0, 1)]))), [out]


@case("CreateSequentialPath", runs=(1, 2))
def sequential_path(c, at, w):
    P0 = 0x200; a, b = R.choice([(0, 3), (0, 3), (0, 1), (1, 3), (2, 0), (1, 1)])
    path = dict(m_nStartControlPointNumber=whole(P0, a), m_nMidControlPointNumber=whole(P0 + 4, R.choice([-1, -1, 2])), m_nEndControlPointNumber=whole(P0 + 8, b),
                m_nBulgeControl=whole(P0 + 0xc, R.randint(0, 2)), m_flBulge=fl(P0 + 0x10, R.choice([0.0, uni(-3, 9)])), m_flMidPoint=fl(P0 + 0x14, uni(0, 1)),
                m_vStartPointOffset=triple(P0 + 0x18, r3(5)), m_vMidPointOffset=triple(P0 + 0x24, r3(5)), m_vEndOffset=triple(P0 + 0x30, r3(5)))
    return dict(m_fMaxDistance=fl(0x1e8, R.choice([0.0, uni(0, 9)])), m_flNumToAssign=fl(0x1ec, R.choice([0.0, 1.0, 2.0, 5.0, 8.0, 11.0, uni(1, 20), 100.0])), m_bLoop=flag(0x1f0), m_bCPPairs=flag(0x1f1),
                m_bSaveOffset=flag(0x1f2), m_PathParams=path), [0, 2, 15]


@case("VelocityRadialRandom")
def radial(c, at, w):
    f = dict(m_bPerParticleCenter=flag(0x1e8), m_nControlPointNumber=whole(0x1ec, R.randint(-1, 3)), m_vecPosition=vin(0x1f0), m_vecFwd=vin(0x8c8), m_fSpeedMin=fin(0xfa0), m_fSpeedMax=fin(0x1118),
             m_vecLocalCoordinateSystemSpeedScale=triple(0x1290, R.choice([[1.0] * 3, r3(2), [1.0, 1.0, 0.0]])), m_bIgnoreDelta=flag(0x129d))
    if R.random() < 0.3:
        v = f["m_vecFwd"]; v.update(type=0, literal=R.choice([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 0.0, -2.0], [0.0] * 3])); i32(OBJ + 0x8c8 + 0x10, 0); put(OBJ + 0x8c8 + LIT_VEC, v["literal"])
    if R.random() < 0.3: f["m_vecPosition"] = vin(0x1f0, True)
    if R.random() < 0.15 and w["cur"]:
        w["cur"][0][w["first"]] = list(w["cps"][max(0, f["m_nControlPointNumber"])][0]); at[0] = c.attr(0, 3, w["cur"][0])
    return f, [2]


@case("ColorLitPerParticle")
def color_lit(c, at, w):
    rgb = lambda: [R.randint(0, 255) for _ in range(4)]
    col = lambda o, v: (u.mem_write(OBJ + o, bytes(v)), v)[1]
    light[0] = R.choice([[0] * 3, [255] * 3, rgb()[:3]])
    return dict(m_ColorMin=col(0x200, rgb()), m_ColorMax=col(0x204, rgb()), m_TintMin=col(0x208, R.choice([[0] * 4, rgb()])), m_TintMax=col(0x20c, R.choice([[255] * 4, rgb()])), m_flTintPerc=fl(0x210, R.choice([0.0, 1.0, uni(0, 1), uni(0, 2)])),
                m_nTintBlendMode=whole(0x214, R.randint(0, 4)), m_flLightAmplification=fl(0x218, uni(0, 2))), [6], dict(light=light[0])


if __name__ == "__main__": main()

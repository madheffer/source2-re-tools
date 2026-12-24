"""fields_emu.py for the warps, the noises, the distance and the scalar to vector remap."""
from fields_emu import *


@case("PositionWarp", runs=(1, 2))
def position_warp(c, at, w):
    time = R.choice([0.0, 0.0, uni(0.1, 8), uni(1, 40)])
    return dict(m_vecWarpMin=vin(0x1e8), m_vecWarpMax=vin(0x8c0), m_nScaleControlPointNumber=whole(0xf98, R.choice([-1, -1, 0, 2])), m_nControlPointNumber=whole(0xf9c, R.randint(-1, 3)),
                m_nRadiusComponent=whole(0xfa0, R.randint(-2, 3)), m_flWarpTime=fl(0xfa4, time), m_flWarpStartTime=fl(0xfa8, R.choice([0.0, uni(-1, 4)])),
                m_flPrevPosScale=fl(0xfac, R.choice([1.0, uni(-1, 2)])), m_bInvertWarp=flag(0xfb0), m_bUseCount=flag(0xfb1)), [0, 2, 3]


@case("PositionWarpScalar")
def position_warp_scalar(c, at, w):
    return dict(m_vecWarpMin=triple(0x1e8, r3(3)), m_vecWarpMax=triple(0x1f4, r3(3)), m_InputValue=fin(0x200), m_flPrevPosScale=fl(0x378, R.choice([1.0, uni(-1, 2)])),
                m_nScaleControlPointNumber=whole(0x37c, R.choice([-1, -1, 0, 2])), m_nControlPointNumber=whole(0x380, R.randint(-1, 3))), [0, 2]


@case("VelocityFromNormal")
def velocity_from_normal(c, at, w):
    return dict(m_fSpeedMin=fl(0x1e8, uni(-50, 50)), m_fSpeedMax=fl(0x1ec, uni(-50, 90)), m_bIgnoreDt=flag(0x1f0)), [2]


@case("AgeNoise")
def age_noise(c, at, w):
    return dict(m_bAbsVal=flag(0x1e8), m_bAbsValInv=flag(0x1e9), m_flOffset=fl(0x1ec, uni(-3, 3)), m_flAgeMin=fl(0x1f0, uni(-0.5, 1)), m_flAgeMax=fl(0x1f4, uni(0, 1.5)),
                m_flNoiseScale=fl(0x1f8, uni(-3, 3)), m_flNoiseScaleLoc=fl(0x1fc, uni(-1, 1)), m_vecOffsetLoc=triple(0x200, r3(20))), [8], dict(reads=[1])


@case("CreationNoise")
def creation_noise(c, at, w):
    return dict(m_nFieldOutput=whole(0x1e8, R.choice([3, 3, 4, 7, 12, 16, 20, 5, 6])), m_bAbsVal=flag(0x1ec), m_bAbsValInv=flag(0x1ed), m_flOffset=fl(0x1f0, uni(-3, 3)),
                m_flOutputMin=fl(0x1f4, uni(-1, 5)), m_flOutputMax=fl(0x1f8, uni(-1, 9)), m_flNoiseScale=fl(0x1fc, uni(-3, 3)), m_flNoiseScaleLoc=fl(0x200, uni(-1, 1)),
                m_vecOffsetLoc=triple(0x204, r3(20)), m_flWorldTimeScale=fl(0x210, R.choice([0.0, 0.0, uni(0, 0.01)]))), [struct.unpack("<i", u.mem_read(OBJ + 0x1e8, 4))[0]]


@case("DistanceToCPInit")
def distance_to_cp(c, at, w):
    out = R.choice([3, 3, 7, 16, 4, 1, 6]); near = R.random() < 0.15
    f = dict(m_nFieldOutput=whole(0x1e8, out), m_flInputMin=fin(0x1f0), m_flInputMax=fin(0x368), m_flOutputMin=fin(0x4e0), m_flOutputMax=fin(0x658), m_nStartCP=whole(0x7d0, R.randint(-1, 3)),
             m_bLOS=flag(0x7d4), m_nTraceSet=whole(0x858, R.randint(0, 3)), m_flMaxTraceLength=fin(0x860), m_flLOSScale=fl(0x9d8, uni(0, 2)), m_nSetMethod=whole(0x9dc, R.randint(0, 5)),
             m_bActiveRange=flag(0x9e0, 0.4), m_vecDistanceScale=triple(0x9e4, R.choice([[1.0] * 3, r3(2)])), m_flRemapBias=fl(0x9f0, R.choice([0.5, 0.5, uni(0, 1), 0.0])))
    if R.random() < 0.7: f["m_flInputMin"] = fix(0x1f0, uni(0, 60)); f["m_flInputMax"] = fix(0x368, f["m_flInputMin"]["literal"] if near else uni(60, 300))
    if R.random() < 0.6: f["m_flMaxTraceLength"] = fix(0x860, R.choice([-1.0, uni(5, 200)]))
    return f, [out]


@case("RemapScalarToVector")
def scalar_to_vector(c, at, w):
    out, src = R.choice([0, 0, 0, 6, 21, 3]), R.choice([8, 8, 3, 7, 1, 4, 11]); lo = uni(0, 2)
    return dict(m_nFieldInput=whole(0x1e8, src), m_nFieldOutput=whole(0x1ec, out), m_flInputMin=fl(0x1f0, lo), m_flInputMax=fl(0x1f4, R.choice([uni(2, 6), uni(2, 6), lo])),
                m_vecOutputMin=triple(0x1f8, r3(20)), m_vecOutputMax=triple(0x204, r3(20)), m_flStartTime=fl(0x210, R.choice([-1.0, uni(0, 2)])), m_flEndTime=fl(0x214, R.choice([-1.0, uni(1, 6), uni(1, 6)])),
                m_nSetMethod=whole(0x218, R.randint(0, 5)), m_nControlPointNumber=whole(0x21c, R.randint(0, 3)), m_bLocalCoords=flag(0x220), m_flRemapBias=fl(0x224, R.choice([0.5, 0.5, uni(0, 1)]))), [out, 2], dict(reads=[src])


if __name__ == "__main__": main()

"""Cases of op2_emu.py with control points and components outside their range, for the classes whose post-load puts them back
(clamps_emu.py): the function has to run with the value the post-load leaves.

    python op2_emu.py <out.json> [rounds] [seed] "" clamp_cases

The classes other case files have keep their own fields there and get such values on top; for the others the fields are random. A
point that may stay 64 (cp-usage-clamps.ts) is not given more than 63: the dll reads behind its table there."""
import importlib, os, re
import op2_emu as X
from op2_emu import *
from op2_emu import R, F, r3, unit

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "particles", "cp-usage-clamps.ts"), encoding="utf8").read()
CLAMPS = {m[1]: [(n, None if hi == "null" else int(hi), None if lo == "null" else int(lo)) for n, hi, lo in re.findall(r"\['([\w.]+)', (-?\w+), (-?\w+)\]", m[2])] for m in re.finditer(r"^  C_OP_(\w+): (\[.*\]),", TABLE, re.M)}
# the fields that follow another one (post-load.ts)
CLAMPS["RemapSpeedtoCP"] = []; CLAMPS["SetChildControlPoints"] = []
OLD = {}
import rare_cases
DVT_KEPT = bytes(u.mem_read(rare_cases.DVT, 0x400))  # hitbox_world.py's records lie on it
for n in ("op2_cases", "op3_cases", "op4_cases", "op5_cases", "rare_cases", "workshop_cases", "hitbox_cases"):
    for k, v in importlib.import_module(n).SPECS.items():
        if k in CLAMPS: OLD.setdefault(k, v)


def out_of_range(cls, f):
    """Some of the class' ranged fields, on either side."""
    for n, hi, lo in CLAMPS[cls]:
        if R.random() < 0.4: continue
        if cls == "LockToSavedSequentialPath": f["m_PathParams"]["m_nMidControlPointNumber"] = R.choice([-9, -2, 64, 70]); continue  # the ends fix how many paths the case has
        far = ([-7, -2] if lo is not None else []) + ([hi + 1, hi + 9] if hi not in (None, 64) else [])
        a, _, b = n.partition(".")
        if b: f[a] = {**f.get(a, {}), b: R.choice(far)}
        else: f[n] = R.choice(far)
    if cls == "RemapSpeedtoCP" and R.random() < 0.6: f["m_nOutControlPointNumber"] = f["m_nInControlPointNumber"] = R.randint(0, 3)
    if cls == "SetChildControlPoints": f.update(m_nFirstControlPoint=R.choice([58, 62, 63]), m_nNumControlPoints=R.choice([4, 9, 70]))
    if cls == "SetControlPointsToParticle": f.update(m_nFirstSourcePoint=R.choice([58, 62, 63]), m_nNumControlPoints=R.choice([4, 9, 70]))
    return f


def wrapped(cls):
    def spec(c, w):
        for i in range(4, 64): put(c.CPS + 0xe0 * i + 0x3c, [1, 0, 0, 0, 0, 1, 0, 1, 0])  # the axes a step ago, as a collection makes them (0x18003bc2f)
        if cls == "DecayMaintainCount": u.mem_write(rare_cases.DVT, DVT_KEPT)
        k = OLD[cls](c, w); k["f"] = out_of_range(cls, k["f"]); return k
    return spec


def anything(cls, **own):
    """Random fields of a class no other file has."""
    def spec(c, w):
        f = {}
        for n, (ty, _) in fields_of("C_OP_" + cls).items():
            if n.startswith(("m_flOp", "m_nOp", "m_bDisable", "m_bNormalizeToStop", "m_nTools", "m_Notes")): continue
            if ty.endswith("VecInput"): f[n] = vin(20)
            elif ty == "CParticleCollectionFloatInput": f[n] = once()
            elif ty.endswith("FloatInput"): f[n] = fin()
            elif ty == "CParticleTransformInput": f[n] = tin()
            elif ty == "bool": f[n] = R.random() < 0.5
            elif ty == "float32": f[n] = F(R.uniform(-3, 9))
            elif ty == "Vector": f[n] = r3(20)
            elif ty == "int32": f[n] = R.randint(0, 3)
        f.update({k: v() for k, v in own.items()}); return dict(f=out_of_range(cls, f))
    return spec


def from_snapshot(c, w):
    import hitbox_world as W
    out = R.choice([0, 0, 2, 21, 3]); k = anything("SetFromCPSnapshot", m_nAttributeToWrite=lambda: out, m_nAttributeToRead=lambda: R.choice([0, -1, 21] if out != 3 else [3, -1]), m_nRandomSeed=lambda: R.choice([0, 7]), m_flInterpolation=lambda: R.choice([lit(1), fin()]))(c, w)
    k["f"].pop("m_strSnapshotSubset", None); at = max(0, min(63, k["f"]["m_nControlPointNumber"])); snap = W.snapshot(W.COLS, False); u64(c.CPS + 0xe0 * at + 0x78, W.COLS)
    u64(W.TYPES + 0x10 + 0x120, 0x1800b2400); i32(0x18065a520, *(1 if a in VEC else 2 if a in INT else 0 for a in range(49)))  # the attributes' types
    i32(0x18065c7c8, 10, 10)  # its messages, said ten times already
    return {**k, "hit": dict(cp=at, rec=None, may=[True] * 3, snap=snap)}


# LagCompensation, PercentageBetweenTransformLerpCPs, RemapVectortoCP, SetControlPointToCPVelocity, SetControlPointOrientationToCPVelocity,
# SetRandomControlPointPosition and SetControlPointFieldToWater have no port to compare with: only their reports read the ranges.
OUT = lambda *a: lambda: R.choice(a)
SPECS = {**{k: wrapped(k) for k in OLD},
         "DampenToCP": anything("DampenToCP"),
         "SetControlPointToCenter": anything("SetControlPointToCenter", m_nSetParent=OUT(0, 1, 2)),
         "SetControlPointToPlayer": anything("SetControlPointToPlayer", m_nPosition=OUT(0, 1, 2, 3)),
         "SetFromCPSnapshot": from_snapshot}

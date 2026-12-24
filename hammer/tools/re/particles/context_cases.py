"""Cases of op2_emu.py for the context init (vf 0x58) and the reset of a restart in place (vf 0xa8) of workshop_cases.py's classes that
keep a context, of ExternalWindForce and of SetFloatCollection (its reset only draws): the case leaves an earlier run's context, the dll's own function goes over it, then the operator runs.

    python op2_emu.py <out.json> [rounds] [seed] "" context_cases
"""
import op3_cases, op5_cases
import workshop_cases as K
from op2_emu import R

NAMES = ("ExternalWindForce", "SetFloatCollection", "SetControlPointToWaterSurface", "NormalLock", "PinParticleToCP", "RepeatedTriggerChildGroup", "PlayEndCapWhenFinished", "LockToSavedSequentialPath", "InheritFromParentParticles")
ALL = {**op3_cases.SPECS, **op5_cases.SPECS, **K.SPECS}


def again(cls):
    def spec(c, w): return {**ALL[cls](c, w), "again": R.choice(["init", "reset"])}
    return spec


SPECS = {n: again(n) for n in NAMES}

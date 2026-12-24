"""The operator that looks through the view's camera, for op2_emu.py (python op2_emu.py out.json rounds seed "" view_cases)."""
from op2_emu import *
from op2_emu import R, F, r3
from op2_cases import flag, SCALAR
from op3_cases import remap_part
from rare_cases import METHODS
import view_world as view
view.install(Q)


def screen_target(c, w):
    view.VIEW[0] = v = view.camera() if R.random() < 0.9 else None; u64(c.BASE + 0x18, view.DEFS)
    return dict(f=dict(m_vecTargetPosition=R.choice([vin(300), vin(9), VLIT(v["origin"] if v else r3(9))]), m_bOututBehindness=flag(0.7), m_nBehindFieldOutput=R.choice([*SCALAR, -1]), m_nBehindSetMethod=R.choice(METHODS), m_flBehindOutputRemap=remap_part()), view=v)


SPECS = dict(ScreenSpacePositionOfTarget=screen_target)

"""Cases where a vector goes into a scalar field that the inputs read as it is (0x18005ad30 hands out a pointer into the field): the specs of
the other case modules with outputs and attribute inputs drawn from the same three fields.

    python op2_emu.py <out.json> [rounds] [seed] [class,class..] live_cases
"""
import op2_emu
import rest_cases, rare_cases, workshop_cases, op2_cases, op3_cases, op4_cases, op5_cases

FIELDS = [3, 7, 16]
MODULES = (rest_cases, rare_cases, workshop_cases, op5_cases, op4_cases, op3_cases, op2_cases)
for m in MODULES:
    for name in ("VEC_OUT", "VECTOR_OUT"):
        if hasattr(m, name): getattr(m, name)[:] = FIELDS
op2_emu.fin.__defaults__ = ((21, 21, 21, 0, 23), -5, 5)
op2_emu.vin.__defaults__ = (9, (11, 11, 11, 12, 3), op2_emu.fin)
SPECS = {k: v for m in MODULES for k, v in m.SPECS.items()}

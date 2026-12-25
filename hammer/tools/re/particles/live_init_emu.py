"""live_cases.py for the initializers: attr_emu.py's or a fields_<group>_emu.py's classes with float inputs that are one of three fields as it
is, and vectors written into those fields.

    python live_init_emu.py <module> <out.json> [rounds] [seed] [class,class..]
"""
import importlib, sys
module = sys.argv.pop(1)
import init_emu, attr_emu

# attr_emu.py and shape_emu.py have only field 3 of the three
FIELDS, R = [3] if module in ("attr_emu", "shape_emu") else [3, 7, 16], attr_emu.R
make, pick = attr_emu.float_input, R.choice


def float_input(at, *a, **k):
    f = make(at, *a, **k)
    if R.random() < 0.7:
        f.update(type=21, map=0, attr=pick(FIELDS)); attr_emu.i32(at + 0x10, 21, 0); attr_emu.i32(at + 0x64, f["attr"])
    return f


def choice(l):
    """An output's list (it has the normal, 21) becomes one of the fields half the time."""
    x = pick(l)
    if module == "shape_emu" and l == [0, 21]: return x  # a vector read of field 3 would run past its short array
    return pick(FIELDS) if isinstance(x, int) and 21 in l and all(isinstance(v, int) for v in l) and R.random() < 0.5 else x


R.choice = choice
for m in [m for m in list(sys.modules.values()) if getattr(m, "float_input", None) is make]: m.float_input = float_input
m = importlib.import_module(module)
if 'fields_emu' in sys.modules: sys.modules['fields_emu']._attrs = lambda f: range(49)  # record every attribute: field inputs are among the three as well
if hasattr(m, "main"): m.main()
else: exec(compile(open(m.__file__, encoding="utf-8").read().split('if __name__ == "__main__":')[1].replace("\n    ", "\n").strip(), module, "exec"), vars(m))

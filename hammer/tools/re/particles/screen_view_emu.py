"""The camera a tool scene shows the particles (web screen-view.ts): hammer.dll's CFrustum update 0x180c33e30 in unicorn, with the
world's place in the view made before it as 0x180c33bd0 does (0x180bf8890, 0x180bfa9a0) from particles.dll's AngleMatrix
0x18035c290. python screen_view_emu.py out.json rounds seed"""
import sys
from fields_i_emu import *
from fields_f_emu import _t0
SWAP, AT, TMP = MAP + 0x21e4ac0, OBJS + 0xa000, OBJS + 0xb000
put(SWAP, [0.0, 0.0, -1.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0])  # what the axis swap's own initializer leaves there (the ctor 0x1804a6d80 holds its inverse)
tan = _t0.V_tanf; tan.restype, tan.argtypes = ctypes.c_float, [ctypes.c_float]
hook_import(MAP + 0x169d0d0, lambda uc: set_xmm_f(0, tan(xmm_f(0))))


def one():
    c = dict(pos=r3(900), ang=[R.choice([0.0, 90.0, uni(-90, 90), uni(-90, 90)]), uni(-180, 180), R.choice([0.0, 0.0, uni(-180, 180)])], fov=R.choice([30.0, 60.0, uni(5, 150)]), aspect=R.choice([1.0, uni(0.3, 4)]), near=R.choice([1.0, uni(0.01, 9)]), far=R.choice([10000.0, uni(20, 40000)]))
    u.mem_write(AT, bytes(0x800)); put(AT, [*c["pos"], *c["ang"], c["fov"], c["aspect"], c["near"], c["far"]]); put(AT + 0x170, [-1.0, -1.0, 1.0, 1.0]); put(AT + 0x408, [1.0])
    call(0x18035c290, AT + 0xc, AT + 0x1a8)
    for k in range(3): put(AT + 0x1b4 + 16 * k, [c["pos"][k]])
    call(MAP + 0xbf8890, AT + 0x1a8, SWAP, TMP); call(MAP + 0xbfa9a0, TMP, AT + 0x1d8); call(MAP + 0xc33e30, AT)
    lanes = [get(AT + 0x30 + 0xa0 * b + 16 * a, 4) for b in (0, 1) for a in range(4)]
    return dict(c, planes=[[lanes[4 * (i // 4) + a][i % 4] for a in range(4)] for i in range(8)], toScreen=list(get(AT + 0x288, 16)))


if __name__ == "__main__":
    a = sys.argv; R.seed(int(a[3])); out = [one() for _ in range(int(a[2]))]
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases")

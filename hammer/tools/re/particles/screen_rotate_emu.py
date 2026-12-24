"""C_OP_RenderScreenVelocityRotate's draw 0x1802de790 on a fake view, for web/src/features/particle-render/screen-velocity-rotate.test.ts.
python screen_rotate_emu.py out.json rounds seed"""
from op2_emu import *
from op2_emu import R, F
X = HEAP + 0xc8_0000; ARGS, VIEW, SEEN, LAYER = X, X + 0x1000, X + 0x3000, X + 0x3100
hook_import(0x1804678e8, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0x180018100))  # the profiler's scope; what it gives is called at its end


def one():
    c, w = collection(); B, n = c.BASE, w["n"]; given = dict(m_flForwardDegrees=R.choice([-90.0, 0.0, F(R.uniform(-400, 400))]), m_flRotateRateDegrees=F(R.uniform(-9, 9)))
    ready("C_OP_RenderScreenVelocityRotate", OBJ, given, B); rows = [[F(R.uniform(-1, 1)) for _ in range(3)] + [F(R.uniform(-900, 900))] for _ in range(2)]
    if R.random() < 0.15: w["cur"][0][0] = [F(3e38), F(3e38), 0.0]; put(AREA, [F(3e38)]); put(AREA + 16, [F(3e38)])
    u.mem_write(ARGS, bytes(0x100)); u64(ARGS + 8, VIEW); u64(ARGS + 0x10, LAYER); u64(ARGS + 0x48, B); u64(ARGS + 0x60, SEEN); put(SEEN, [1.0, 1.0]); put(VIEW + 0x10, r3(200)); put(VIEW + 0x194, r3(1)); put(VIEW + 0x1e8, sum(rows, []))
    at = R.random() < 0.5; put(B + 0x210, [-300.0] * 3 + [300.0] * 3 if at else [900.0] * 3 + [901.0] * 3)  # the camera in the system's box, or not
    call(0x1802de790, OBJ, ARGS)
    return dict({q: w[q] for q in ("time", "dt", "prevDt", "sysSeed", "counter", "earlier", "n")}, first=0, cps=[], cur={a: w["cur"][a] for a in (0, 2, 4)}, f=given, rows=rows, roll=[x[0] for x in read_bank(4, n)])


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3])); out = [one() for _ in range(int(a[2]))]
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases")

"""Run particles 20261124's gradient fill 0x180371b40 (a CColorGradient's stops into n RGBA texels) in unicorn over random
stops, for texture-layers.test.ts.

    python gradient_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES = the folder holding particles / tier0 20261124)
"""
from shape_emu import *
import shape_emu as H

STOPS, OUT, GRAD = HEAP + 0x1000, HEAP + 0x4000, HEAP + 0x800


def case():
    n = R.choice([0, 1, 1, 2, 2, 3, 4, 5, 8])
    pos = [F(R.choice([R.uniform(-0.2, 1.2), R.uniform(0, 1), R.randint(0, 64) / 64])) for _ in range(n)]
    if R.random() < 0.8: pos.sort()
    if n > 1 and R.random() < 0.3: pos[1] = pos[0]
    rgba = [[R.randint(0, 255) for _ in range(4)] for _ in range(n)]
    i32(GRAD, n); u64(GRAD + 8, STOPS)
    for i in range(n): put(STOPS + 8 * i, [pos[i]]); u.mem_write(STOPS + 8 * i + 4, bytes(rgba[i]))
    call(0x180371b40, GRAD, OUT, 64, 0)
    return dict(pos=pos, rgba=rgba, out=bytes(u.mem_read(OUT, 256)).hex())


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3]) if len(a) > 3 else 20261223)
    out = [case() for _ in range(int(a[2]) if len(a) > 2 else 40)]
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases")

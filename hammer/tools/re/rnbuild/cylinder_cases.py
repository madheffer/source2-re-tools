"""vphysics2.dll 20261124 RnHullCreateCylinder 0x1801ad370 (export 13) run in unicorn (V_cosf / V_sinf natively from
tier0_20261124.dll, as rb_emu does), default parameters (null, as navsystem's AddJumps passes); dumps the CRnHull for
web/src/lib/rnbuild/rn-hull-cylinder.test.ts.

    python cylinder_cases.py <out.json>
"""
import json, random, sys
from rb_emu import RbEmu, f32
from rnhull_cases import dump


def cases():
    R = random.Random(13)
    out = [([0, 0, 0], [0, 0, 72], 16), ([0, 0, 18], [0, 0, 54], 16), ([10, -20, 5], [10, -20, 5.02], 4),
           ([0, 0, 0], [0, 0, -40], 8), ([1, 2, 3], [41, 2, 3], 5), ([0, 0, 0], [0, 30, 0], 2.5),
           ([0, 0, 0], [0, 0, 0.03125], 1), ([0, 0, 0], [0, 0, 0.03], 1), ([5, 5, 5], [6, 7, 9], 0.5)]
    for _ in range(40):
        a = [R.uniform(-500, 500) for _ in range(3)]
        if R.random() < 0.5:
            b = [a[0], a[1], a[2] + R.choice([72, 54, 32, 18, 35.5, R.uniform(0.01, 300)])]
        else:
            b = [a[k] + R.uniform(-100, 100) for k in range(3)]
        out.append((a, b, R.choice([16, 15, 8, R.uniform(0.1, 64)])))
    return [([f32(x) for x in a], [f32(x) for x in b], f32(r)) for a, b, r in out]


if __name__ == "__main__":
    e = RbEmu()
    res = []
    for a, b, r in cases():
        e.reset()
        p = e.call(0x1801ad370, e.putf(a), e.putf(b), ("f", r), 0)
        res.append({"a": a, "b": b, "radius": r, "hull": dump(e, p) if p else None,
                    "warnings": len(e.warnings)})
        print(a, b, r, "->", p and len(res[-1]["hull"]["vertices"]) // 3, file=sys.stderr)
    json.dump(res, open(sys.argv[1], "w"))

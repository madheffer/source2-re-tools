"""hammer.dll 20261112 FUN_180c2fb90 with split 1 in unicorn: the expected outputs of web/src/lib/lights/omni-split.ts
(omni-split.vectors.json). FUN_180c2fb90(desc[6 x 300], &colour, split, range, outer, inner, tube, skirt, scale 1.0)
returns the piece count; each piece's 75 floats (300 bytes) are dumped.

python tools/re/lights/omni_split_emu.py > web/src/lib/lights/omni-split.vectors.json
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hammer_emu import HammerEmu, f32  # noqa: E402


def run(emu, rng, outer, inner, tube, skirt, split=1, scale=1.0):
    emu.fresh()
    desc = emu.put(bytes(300 * 7))
    col = emu.putf(1.0, 0.5, 0.25)
    n = emu.call(0x180c2fb90, (desc, col, split), xmm={3: rng},
                 stack=[("f", outer), ("f", inner), ("f", tube), ("f", skirt), ("f", scale)]) & 0xffffffff
    return n, [emu.readf(desc + 300 * i, 75) for i in range(n)]


def clean(f):
    return [None if math.isnan(x) else x for x in f]


def main():
    emu = HammerEmu()
    cases = []
    grid = [(rng, o, i, t, 0.0) for rng in (256.0, 37.5)
            for o, i in ((180, 180), (180, 0), (150, 120), (135, 90), (120, 60), (100, 30), (90, 0), (90, 90),
                         (60, 30), (45, 10), (44, 44), (30, 20), (10, 5), (1, 0))
            for t in (0.0, 24.0)]
    grid += [(1000.0, 180, 180, 0.0, 0.1), (1000.0, 90, 0, 0.0, 0.1), (100.0, 60, 30, 24.0, 0.1), (100.0, 30, 20, 0.0, 0.1)]
    for g in grid:
        a = [f32(x) for x in g]
        n, pieces = run(emu, *a)
        # per piece the projection and near plane (+0x00, +0x80); the shared fields once: apex + D, colour, range fade,
        # cone (+0x90, +0xb4, +0xc8, +0xe0)
        p0 = pieces[0]
        cases.append({"in": a, "n": n, "pieces": [clean(p[0:16] + p[32:36]) for p in pieces],
                      "shared": clean(p0[36:40] + p0[45:48] + p0[50:52] + p0[56:59])})
    print(json.dumps({"split": cases}))


if __name__ == "__main__":
    main()

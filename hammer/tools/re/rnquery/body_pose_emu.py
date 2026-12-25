"""A Hammer physics body's pose in unicorn (vphysics2.dll 20261124): the expected outputs of
web/src/lib/navgen/input/rn-world.ts setPose / bodyTransform.

    python body_pose_emu.py web/src/lib/navgen/input/rn-world.vectors.json

Each case: a fresh body (init 0x1801b5c40(body, (0, 0, 0) DAT_1803f4280, quaternion (0, 0, 0, 1) as static init
0x1800010a0 leaves DAT_18055e8b0, comScale 1.0), then the pose setter 0x1801bcf70(body, {position, quaternion})
(0x1801bd3b0's first call), then comScale +0x88 = s as 0x1801bca60 writes it, then the body wrapper's vf 0x1b0
0x180011fb0 (wrapper +8 = body). The file holds +0xfc, +0x120 and vf 0x1b0's position, scale and quaternion.
"""
import json, math, random, struct, sys
from rn_emu import Emu, f32

INIT, SET_POSE, GET_XF = 0x1801b5c40, 0x1801bcf70, 0x180011fb0
R = random.Random(7)


def quat():
    k = R.random()
    if k < 0.15:
        return [0.0, 0.0, 0.0, 1.0]
    if k < 0.25:
        return [f32(R.uniform(-1e-8, 1e-8)), 0.0, 0.0, 1.0]
    v = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in v))
    return [f32(x / n) for x in v]


def pos():
    k = R.random()
    if k < 0.15:
        return [0.0, 0.0, 0.0]
    if k < 0.25:
        return [f32(R.uniform(-1e-7, 1e-7)) for _ in range(3)]
    return [f32(R.uniform(-8000, 8000)) for _ in range(3)]


def run(e, c):
    body = e.put(bytes(0x260))
    zero = e.putf(0.0, 0.0, 0.0, 0.0)
    ident = e.putf(0.0, 0.0, 0.0, 1.0)
    e.call(INIT, (body, zero, ident, 0x3f800000), xmm={3: 1.0})
    world = e.put(bytes(0x1000))
    e.u.mem_write(body + 0x58, struct.pack("<Q", world))
    xf = e.putf(*c["p"], 0.0, *c["q"])
    e.call(SET_POSE, (body, xf))
    e.u.mem_write(body + 0x88, struct.pack("<f", c["s"]))
    wrap = e.put(struct.pack("<QQ", 0, body))
    out = e.malloc(0x20)
    e.call(GET_XF, (wrap, out))
    return {"com": e.readf(body + 0xfc, 3), "rot": e.readf(body + 0x120, 4), "xf": e.readf(out, 8)}


def main(path):
    e = Emu(dpps=True)  # the hardware's dpps sum (rn_emu.py)
    res = []
    for i in range(200):
        c = {"p": pos(), "q": quat(), "s": R.choice([1.0, f32(1.7), f32(0.25)])}
        e.reset()
        res.append({"case": c, "out": run(e, c)})
    with open(path, "w") as fh:
        json.dump(res, fh, separators=(",", ":"))
    print("cases", len(res))


if __name__ == "__main__":
    main(sys.argv[1])

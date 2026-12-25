"""A multi-body aggregate's body poses in unicorn (vphysics2.dll 20261124): the expected outputs of
web/src/features/nav-tool/gather/agg-start-pose.ts and web/src/lib/navgen/input/rn-body-pose.ts.

    python agg_pose_emu.py web/src/features/nav-tool/gather/agg-start-pose.vectors.json \
        web/src/lib/navgen/input/rn-body-pose.vectors.json

start: 0x180045630's bones path on a transform (position, quaternion) and bindPose[i] (3x4) with instance scale s:
0x18008a630(q, out, t) → A, B = bind pose with its translation × s, 0x18008bbe0(A, B, C), 0x18008c990(scale, C, N),
0x180089160(N) → quaternion (xmm0); position N[3], N[7], N[11].
body: init 0x1801b5c40(body, com, rot, comScale), local centre +0xc8 = L, then 0x1801bcf70(body, {p, q}) and
0x1801bca60(body, s2) (no shapes); +0xfc com, +0x120 rotation, +0x88 comScale.
"""
import json, math, random, struct, sys
from rn_emu import Emu, f32

QMAT, MUL, NORM, MQUAT = 0x18008a630, 0x18008bbe0, 0x18008c990, 0x180089160
INIT, SET_POSE, SET_SCALE = 0x1801b5c40, 0x1801bcf70, 0x1801bca60
R = random.Random(11)


def quat():
    if R.random() < 0.1:
        return [0.0, 0.0, 0.0, 1.0]
    v = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in v))
    return [f32(x / n) for x in v]


def vec(r):
    return [f32(R.uniform(-r, r)) for _ in range(3)]


def bind():
    # a rotation (sometimes with a column scale) and a translation, as 3 rows of 4
    q = quat()
    x, y, z, w = q
    m = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    sc = [R.choice([1.0, 1.0, 0.5, 2.0, -1.0]) for _ in range(3)]
    t = vec(200)
    return [f32(m[r][c] * sc[c]) if c < 3 else t[r] for r in range(3) for c in range(4)]


def start(e, c):
    q = e.putf(*c["q"])
    t = e.putf(*c["p"], 1.0)
    out = e.malloc(0x40)
    a = e.call(QMAT, (q, out, t))
    A = e.readf(a, 12)
    B = list(c["bind"])
    for k in (3, 7, 11):
        B[k] = f32(B[k] * c["s"])
    pa, pb, pc = e.putf(*A), e.putf(*B), e.malloc(0x40)
    e.call(MUL, (pa, pb, pc))
    C = e.readf(pc, 12)
    sc, pn = e.malloc(0x10), e.malloc(0x40)
    e.call(NORM, (sc, e.putf(*C), pn))
    N = e.readf(pn, 12)
    e.call(MQUAT, (pn,))
    x0 = e.u.reg_read(e_xmm0())
    rot = list(struct.unpack("<4f", x0.to_bytes(16, "little")))
    return {"A": A, "C": C, "N": N, "rot": rot, "pos": [N[3], N[7], N[11]]}


def e_xmm0():
    from unicorn.x86_const import UC_X86_REG_XMM0
    return UC_X86_REG_XMM0


def body(e, c):
    b = e.put(bytes(0x260))
    e.call(INIT, (b, e.putf(*c["com"], 0.0), e.putf(*c["rot"]), struct.unpack("<I", struct.pack("<f", c["s0"]))[0]), xmm={3: c["s0"]})
    e.u.mem_write(b + 0x58, struct.pack("<Q", e.put(bytes(0x1000))))
    e.u.mem_write(b + 0xc8, struct.pack("<3f", *c["L"]))
    e.call(SET_POSE, (b, e.putf(*c["p"], 0.0, *c["q"])))
    mid = {"com": e.readf(b + 0xfc, 3), "rot": e.readf(b + 0x120, 4)}
    e.call(SET_SCALE, (b,), xmm={1: c["s2"]})
    return {"mid": mid, "com": e.readf(b + 0xfc, 3), "rot": e.readf(b + 0x120, 4), "scale": e.readf(b + 0x88, 1)[0]}


def main(path, path2):
    e = Emu(dpps=True)
    res = {"start": [], "body": []}
    for _ in range(150):
        c = {"p": vec(4000), "q": quat(), "bind": bind(), "s": R.choice([1.0, f32(1.5), f32(0.75)])}
        e.reset()
        res["start"].append({"case": c, "out": start(e, c)})
    for _ in range(150):
        c = {"com": vec(3000), "rot": quat(), "s0": R.choice([1.0, f32(1.25)]), "L": vec(40) if R.random() < 0.8 else [0.0, 0.0, 0.0],
             "p": vec(3000), "q": quat(), "s2": R.choice([1.0, f32(1.0005), f32(2.5), f32(0.4), -1.0])}
        e.reset()
        res["body"].append({"case": c, "out": body(e, c)})
    with open(path, "w") as fh:
        json.dump(res["start"], fh, separators=(",", ":"))
    with open(path2, "w") as fh:
        json.dump(res["body"], fh, separators=(",", ":"))
    print("cases", len(res["start"]), len(res["body"]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

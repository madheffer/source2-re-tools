"""Run particles 20261124's C_OP_ControlpointLight (its four lights' ctor 0x1801bf5c0, post-load 0x1801d9e70, vf 0x110 = 0x1801da1b0) in
unicorn on attr_emu.py's fake collection. Writes the inputs and the result bits for control-point-light.test.ts.

    python cp_light_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES = the folder holding particles / tier0 20261124)

The rsqrtps / rcpps of the operator and of the light (0x180376e70) run natively, and so do tier0's V_cosf / V_tanf / V_sincosf.
"""
from attr_emu import *
import attr_emu as A

LIGHT, POST, OPERATE = 0x1801bf5c0, 0x1801d9e70, 0x1801da1b0
for a, op, src, dst in ((0x1801daa2f, 0x52, 2, 2), (0x1801daabc, 0x52, 2, 1), (0x1801dab49, 0x52, 0, 0), (0x1801dabd3, 0x52, 0, 2),
                        (0x1803771e8, 0x53, 2, 14), (0x18037723d, 0x52, 1, 0)): native_sse(a, op, src, dst)
for slot, name in ((0x1804677c8, "V_cosf"), (0x180467268, "V_tanf")):
    fn = getattr(A._t0, name); fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]
    hook_import(slot, lambda uc, fn=fn: set_xmm_f(0, fn(xmm_f(0))))
hook_import(0x1804678a8, lambda uc: None)  # Warning


def one():
    u.mem_write(Collection.ATTRS, bytes(0x4_0000)); c, at, w = world(); B, n = c.BASE, w["first"] + w["n"]
    tint = some(n, lambda: [R.choice([unit(), unit(), 0.0, 1.0]) for _ in range(3)]); at6 = c.attr(6, 3, tint)
    pos = [[F(R.uniform(-300, 300)) for _ in range(3)] for _ in range(n)]
    if R.random() < 0.3: pos[0] = list(w["cps"][0][0])  # on a control point
    c.attr(0, 3, pos)
    i32(B + 0x74, n, (n + 3) // 4); i32(B + 0x164, 64); u64(B + 0x1d8, Q)
    u.mem_write(OBJ, bytes(0x2000))
    for i in range(4): call(LIGHT, OBJ + 0x1f0 + 0x120 * i)
    dist = lambda: R.choice([100.0, 0.0, F(R.uniform(1, 400)), F(R.uniform(1, 400)), -20.0])
    k = dict(scale=R.choice([0.0, 1.0, F(R.uniform(-1, 2))]), cp=some(4, lambda: R.randint(0, 3)), off=some(4, lambda: R.choice([[0.0] * 3, r3(60)])),
             fifty=some(4, dist), zero=some(4, lambda: R.choice([200.0, dist()])), color=some(4, lambda: R.choice([[0] * 3, rgb(), rgb()])),
             spot=some(4, lambda: R.random() < 0.15), dyn=some(4, lambda: R.random() < 0.15), normal=R.random() < 0.5, half=R.random() < 0.3,
             low=R.random() < 0.3, high=R.random() < 0.3, light=rgb())
    put(OBJ + 0x1e0, [k["scale"]]); i32(OBJ + 0x670, *k["cp"]); A.light[0] = k["light"]
    for i in range(4):
        put(OBJ + 0x680 + 12 * i, k["off"][i]); put(OBJ + 0x6b0 + 8 * i, [k["fifty"][i], k["zero"][i]]); u.mem_write(OBJ + 0x6d0 + 4 * i, bytes(k["color"][i] + [255]))
        byte(OBJ + 0x6e0 + i, k["spot"][i]); byte(OBJ + 0x6e4 + i, k["dyn"][i])
    byte(OBJ + 0x6e8, k["normal"]); byte(OBJ + 0x6e9, k["half"]); byte(OBJ + 0x6ee, k["low"]); byte(OBJ + 0x6ef, k["high"])
    call(POST, OBJ, DEF); set_xmm_f(2, 0.5); call(OPERATE, OBJ, B, 0, SEED)
    k.update(w, cur={0: pos, 6: tint}, res=c.read_attr(at6, 3, n))
    return k


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3]) if len(a) > 3 else 20261227); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 24):
        try: out.append(one())
        except Exception as e: s = f"{e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", err or "")

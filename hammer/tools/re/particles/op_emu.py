"""Run particles 20261124's operators, pre-emission operators and forces directly (vf 0x110) in unicorn on attr_emu.py's fake
collection, after their post-load (vf 0x30) and context init (vf 0x58). Writes the inputs and the result bits for
operators-dll.test.ts.

    python op_emu.py <out.json> [rounds] [seed] [class,class..]   (HAMMER_BINARIES = the folder holding particles / tier0 20261124)

- an operator is called (this, collection, strength, context), a force (this, accelerations, collection, 0, blocks, strength,
  context), with the accelerations holding random values already;
- the initial streams (+0x4c8, strides +0x650) hold their own values; the player's query answers random places and turns.
"""
from attr_emu import *
import attr_emu as A

NAMES = ("SetVec", "Noise", "VectorNoise", "DampenToCP", "RemapSpeed", "SetControlPointToCenter", "SetControlPointToPlayer",
         "TurbulenceForce", "TimeVaryingForce", "LocalAccelerationForce")
VTS = {n: vtable_of("C_OP_" + n) for n in NAMES}
FORCES = {n for n in NAMES if n.endswith("Force")}
for a, src, dst in ((0x18020d96d, 0, 0), (0x18020dc63, 2, 1), (0x18020ddf0, 0, 1), (0x18020dfa6, 0, 0), (0x18020e132, 0, 1), (0x18020e2c4, 0, 1)): native_sse(a, 0x52, src, dst)
ACC, GRAND = HEAP + 0x90_0000, HEAP + 0xa0_0000
SCALARS = (3, 4, 5, 7, 12, 16, 20)
some_vec = lambda s: r3(s)
player = {}


def answer_place(uc):
    out = uc.reg_read(UC_X86_REG_RDX); player["where"] = uc.reg_read(UC_X86_REG_R9) & 0xffffffff
    put(out, player["at"]); put(struct.unpack("<Q", uc.mem_read(uc.reg_read(UC_X86_REG_RSP) + 0x28, 8))[0], [player["radius"]])
    uc.reg_write(UC_X86_REG_RAX, out)


def answer_turn(uc):
    out = uc.reg_read(UC_X86_REG_RDX); player["eyes"] = (uc.reg_read(UC_X86_REG_R9) & 0xff) == 0
    put(out, [0.0] * 4 + player["quat"]); uc.reg_write(UC_X86_REG_RAX, out)


hook_import(Q + 0x10 + 0x88, answer_place); hook_import(Q + 0x10 + 0x98, answer_turn)


def points(base):
    """Another collection's control points: 64 of them, at the origin."""
    u.mem_write(base, bytes(0x800)); u64(base + 0x168, base + 0x800); u64(base + 0x170, base + 0x1000); i32(base + 0x164, 64)
    u.mem_write(base + 0x800, bytes(range(64))); u.mem_write(base + 0x1000, bytes(0xe0 * 64))


def fields(cls, c, w):
    B, V = c.BASE, lambda: [F(R.uniform(-20, 20)) for _ in range(3)]
    if cls == "SetVec":
        k = dict(input=vec(OBJ + 0x1e0), out=R.choice([0, 6, 6, 21, 21, 22, 3]), method=R.randint(0, 5), lerp=floats(OBJ + 0x8c0), unit=R.random() < 0.4)
        if R.random() < 0.2: k["input"]["type"] = 4; i32(OBJ + 0x1f0, 4)
        if R.random() < 0.5: k["lerp"].update(type=0, literal=R.choice([1.0, unit()])); i32(OBJ + 0x8d0, 0); put(OBJ + 0x8d8, [k["lerp"]["literal"]])
        i32(OBJ + 0x8b8, k["out"], k["method"]); byte(OBJ + 0xa38, k["unit"]); return k
    if cls == "Noise":
        k = dict(out=R.choice(SCALARS), lo=F(R.uniform(-90, 5)), hi=F(R.uniform(-5, 90)), scale=R.choice([F(0.1), F(R.uniform(-2, 2))]), add=R.random() < 0.5, anim=R.choice([0.0, F(R.uniform(-9, 9))]))
        i32(OBJ + 0x1e0, k["out"]); put(OBJ + 0x1e4, [k["lo"], k["hi"], k["scale"]]); byte(OBJ + 0x1f0, k["add"]); put(OBJ + 0x1f4, [k["anim"]]); return k
    if cls == "VectorNoise":
        k = dict(out=R.choice([0, 0, 2, 6, 21, 3]), lo=V(), hi=V(), scale=R.choice([F(0.1), F(R.uniform(-2, 2))]), add=R.random() < 0.6, offset=R.random() < 0.5, anim=R.choice([0.0, F(R.uniform(-9, 9))]))
        i32(OBJ + 0x1e0, k["out"]); put(OBJ + 0x1e4, k["lo"] + k["hi"] + [k["scale"]]); byte(OBJ + 0x200, k["add"]); byte(OBJ + 0x201, k["offset"]); put(OBJ + 0x204, [k["anim"]]); return k
    if cls == "DampenToCP":
        k = dict(cp=R.choice([0, 1, 2, 3, -4]), range=R.choice([F(R.uniform(50, 900)), 400.0, 0.0, -1.0]), scale=R.choice([1.0, 0.0, 2.0, F(R.uniform(-2, 5))]))
        i32(OBJ + 0x1e0, k["cp"]); put(OBJ + 0x1e4, [k["range"], k["scale"]]); return k
    if cls == "RemapSpeed":
        same = F(R.uniform(0, 900))
        k = dict(out=R.choice(SCALARS + (7, 16)), in0=R.choice([0.0, same]), in1=R.choice([same, 1.0, F(R.uniform(0, 9000))]), lo=F(R.uniform(-3, 3)), hi=F(R.uniform(-3, 3)), method=R.randint(0, 5), ignore=R.random() < 0.5)
        i32(OBJ + 0x1e0, k["out"]); put(OBJ + 0x1e4, [k["in0"], k["in1"], k["lo"], k["hi"]]); i32(OBJ + 0x1f4, k["method"]); byte(OBJ + 0x1f8, k["ignore"]); return k
    if cls == "SetControlPointToCenter":
        k = dict(cp=R.choice([0, 1, 5, 63, 80, -2]), pos=V(), avg=R.random() < 0.6, up=R.randint(0, 2), depth=R.randint(0, 2), bmin=V(), bmax=V(), none=R.random() < 0.15)
        i32(OBJ + 0x1e8, k["cp"]); put(OBJ + 0x1ec, k["pos"]); byte(OBJ + 0x1f8, k["avg"]); i32(OBJ + 0x1fc, k["up"]); put(B + 0x210, k["bmin"] + k["bmax"])
        if k["none"]: i32(B + 0x74, 0); i32(B + 0x78, 0)
        if k["depth"] > 0: points(A.PARENT); u64(B + 0x28, A.PARENT)
        if k["depth"] > 1: points(GRAND); u64(A.PARENT + 0x28, GRAND)
        return k
    if cls == "SetControlPointToPlayer":
        q = [R.gauss(0, 1) for _ in range(4)]; n = sum(x * x for x in q) ** 0.5; q = [F(x / n) for x in q]
        k = dict(cp=R.choice([0, 1, 5, 80]), pos=V(), eyes=R.random() < 0.5, where=R.randint(0, 5), rcp=R.choice([1, 2, 3, 90]), rfield=R.randint(-2, 4), at=V(), radius=F(R.uniform(0, 99)), quat=q)
        T = SCR + 0xa00; put(T, q); call(0x180360cf0, T, T + 0x10, T + 0x20, T + 0x30); k["axes"] = [struct.unpack("<3f", u.mem_read(T + 0x10 * i, 12)) for i in (1, 2, 3)]
        player.update(k); i32(OBJ + 0x1e8, k["cp"]); put(OBJ + 0x1ec, k["pos"]); byte(OBJ + 0x1f8, k["eyes"]); i32(OBJ + 0x1fc, k["where"], k["rcp"], k["rfield"]); u64(B + 0x1d8, Q); return k
    if cls == "TurbulenceForce":
        k = dict(scales=[R.choice([0.0, 1.0, F(R.uniform(-2, 2))]) for _ in range(4)], amounts=[R.choice([[0.0] * 3, V()]) for _ in range(4)])
        put(OBJ + 0x1f0, k["scales"] + sum(k["amounts"], [])); return k
    if cls == "TimeVaryingForce":
        t0 = F(R.uniform(0, 3)); k = dict(t0=t0, a=V(), t1=R.choice([t0, F(R.uniform(0, 6)), 10.0]), b=V())
        put(OBJ + 0x1f0, [k["t0"]] + k["a"] + [k["t1"]] + k["b"]); return k
    k = dict(cp=R.randint(-1, 3), by=R.randint(-1, 3), input=vec(OBJ + 0x1f8)); i32(OBJ + 0x1f0, k["cp"], k["by"]); return k


def one(cls):
    u.mem_write(Collection.ATTRS, bytes(0x4_0000)); c, at, w = world(); B, cur, n = c.BASE, w["cur"], w["first"] + w["n"]
    # a vector written to a scalar field lands on the first block, the last block's unused lanes too: whole blocks only
    whole = cls in ("SetVec", "VectorNoise") and n % 4 == 0
    for a in (1, 4, 5, 6, 7, 12, 16, 20, 22):
        cur[a] = some(n, (lambda: r3(2)) if a in (6, 22) else unit); at[a] = c.attr(a, 3 if a in (6, 22) else 1, cur[a])
    if R.random() < 0.5: cur[2] = [[F(x + R.uniform(-9, 9)) for x in p] for p in cur[0]]; at[2] = c.attr(2, 3, cur[2])
    init, ptr = {}, {a: struct.unpack("<Q", u.mem_read(B + 0x2d8 + 8 * a, 8))[0] for a in cur}
    for a in (0, 2, 3, 4, 5, 6, 7, 12, 16, 20, 21, 22):
        d = 3 if a in (0, 2, 6, 21, 22) else 1; init[a] = some(n, (lambda: r3(3)) if d == 3 else unit); p = c.attr(a, d, init[a])
        u64(B + 0x4c8 + 8 * a, p); byte(B + 0x650 + a, 4 * d); u64(B + 0x2d8 + 8 * a, ptr[a])
    i32(B + 0x74, n, (n + 3) // 4); i32(B + 0x164, 64); u64(B + 0x28, 0)
    u.mem_write(c.CPS + 0xe0 * 4, bytes(0xe0 * 60))
    for i in range(4): byte(c.CPS + 0xe0 * i + 0x90, 1)  # the points hold a position
    t = w["time"]; put(B + 0x40, [t] * 5); s = R.choice([1.0, 1.0, unit()])
    u.mem_write(OBJ, bytes(0x2000)); u64(OBJ, VTS[cls]); byte(OBJ + 0x1b8, 1); H.heap[0] = HEAP + 0x60_0000; seed_thread()
    k = fields(cls, c, w)
    if k.get("out") == 3 and cls in ("SetVec", "VectorNoise") and not whole: k["out"] = 21; i32(OBJ + (0x8b8 if cls == "SetVec" else 0x1e0), 21)
    slots = struct.unpack("<35Q", u.mem_read(VTS[cls], 280))
    if slots[6] != 0x180018100: call(slots[6], OBJ, DEF)
    if slots[11] != 0x180018100: call(slots[11], OBJ, B, SEED)
    if cls in FORCES:
        blocks = (n + 3) // 4; acc = some(n, lambda: r3(50)); u.mem_write(ACC, bytes(0x1000)); p0 = c.next; c.attr(48, 3, acc)
        u.mem_write(ACC, bytes(u.mem_read(p0, blocks * 48))); call(slots[34], OBJ, ACC, B, 0, (blocks, U32(s), SEED)); k["acc"] = acc; k["resAcc"] = c.read_attr(ACC, 3, n)
    else: set_xmm_f(2, s); call(slots[34], OBJ, B, 0, SEED)
    outs = sorted({k.get("out", 0), 0, 2, 3}) if cls not in FORCES else []
    k.update(w, cls=cls, strength=s, init=init, outs=outs, res=[c.read_attr(at[a], 3 if a in (0, 2, 6, 21, 22) else 1, n) for a in outs], drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"])
    if cls.startswith("SetControlPoint"):
        bases = [B] + [A.PARENT, GRAND][:k.get("depth", 0)]; k["points"] = []
        for d, b in enumerate(bases):
            for i in (0, 1, 2, 3, 5, 63):
                e = struct.unpack("<Q", u.mem_read(b + 0x170, 8))[0] + 0xe0 * i; k["points"].append([d, i] + get(e, 3) + (get(e + 0x18, 3) + get(e + 0x30, 3) + get(e + 0x24, 3) if cls.endswith("Player") and i < 4 else []))
    used = ({0, 2, 3, 8, 11, 21} if "input" in k else {0, 2, 3, 8}) | set(outs); k["cur"] = {a: v for a, v in cur.items() if a in used}; k["init"] = {a: v for a, v in init.items() if a in ({0, 21} if "input" in k else set()) | {k.get("out")}}
    return k


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3]) if len(a) > 3 else 20261226); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 11):
        for cls in (a[4].split(",") if len(a) > 4 else NAMES):
            try: out.append(one(cls))
            except Exception as e: s = f"{cls} {e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", err or "")

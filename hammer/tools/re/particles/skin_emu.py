"""The functions that skin a snapshot's points by the model on a control point, in unicorn on op2_emu.py's collection: the
initializer C_INIT_InitSkinnedPositionFromCPSnapshot through 0x1800a0e60, the operators
C_OP_MovementSkinnedPositionFromCPSnapshot, C_OP_SnapshotSkinToBones and C_OP_SnapshotRigidSkinToBones through their vf 0x110. The point's boxes are
hitbox_world.py's; here the model's skeleton, who answers for it, and the snapshot. For skinned-snapshot-dll.test.ts
(skinned-path.vectors.json: C_OP_MovementMoveAlongSkinnedCPSnapshot alone).

    python skin_emu.py <out.json> [rounds] [seed] [class,class..]   (HAMMER_BINARIES and SCHEMA as for op2_emu.py)

It prints which branches no case reached: every instruction of the functions a jump could lead to is watched."""
from op2_emu import *
from op2_emu import R, F, r3, once, lit, fin
import hitbox_world as W
from op2_cases import between, flag

INIT, MOVE, SKIN = "C_INIT_InitSkinnedPositionFromCPSnapshot", "C_OP_MovementSkinnedPositionFromCPSnapshot", "C_OP_SnapshotSkinToBones"
RIGID = "C_OP_SnapshotRigidSkinToBones"
PATH = "C_OP_MovementMoveAlongSkinnedCPSnapshot"
ROOM = HEAP + 0xee_0000
HANDLES, SNAP, OBJECT, VT = ROOM, ROOM + 0x8000, ROOM + 0xc000, ROOM + 0xc100
u64(0x18065ac78, ROOM + 0xd000)  # the convar particle_snapshot_allow_combined_models
WEIGHTS, BONES = 32, 31
W.col_type = lambda a: 3 if a == BONES else 1 if a in (0, 6, 21, WEIGHTS) else 0
NAMES = ["pelvis", "spine_0", "Spine_1", "arm_l", "arm_R", "hand", "leg", "toe", "head_0", ""]
now = {}


def hash_of(name):
    if not name: return 0
    u.mem_write(ROOM + 0xe000, name.encode() + b"\0"); return call(0x1800355f0, ROOM + 0xe000, len(name), 0x31415926) & 0xffffffff


HASH = {n: hash_of(n) for n in NAMES}


def find(uc):
    """0x18037c4e0, the skeleton's table of names."""
    names = now["tables"].get(W.reg(uc, UC_X86_REG_RCX), []); h = W.reg(uc, UC_X86_REG_RDX) & 0xffffffff
    W.ret(uc, next((i for i, n in enumerate(names) if n and HASH[n] == h), -1) & 0xffffffff)


W.stub(0x18037c4e0, find)


def skeleton(i, n):
    """A loaded model of n bones; its handle and what the case tells of it."""
    at = HANDLES + 0x3000 * i; u.mem_write(at, bytes(0x3000)); bone = at + 0x100 + 0x130; names = R.sample(NAMES, n)
    u64(at, at + 0x100); i32(at + 0x20, 1); i32(bone + 0x48, n); u64(bone + 0x38, at + 0x400); u64(bone + 0xe0, at + 0x800); rows = []
    for k, name in enumerate(names):
        u64(at + 0x400 + 8 * k, at + 0x1000 + 0x20 * k); u.mem_write(at + 0x1000 + 0x20 * k, name.encode() + b"\0")
        rows.append([*r3(40), R.choice([1.0, 1.0, F(R.uniform(0.3, 3))]), *W.quat()]); put(at + 0x800 + 0x20 * k, rows[-1])
    now["tables"][bone] = names
    return at, dict(names=names, inverse=rows)


def index(): return R.choice([0xffff, 0xffff, R.randint(0, 9), R.randint(0, 9), R.randint(0, 5), R.randint(0, 5), R.randint(0, 5), R.randint(0, 0xffff)])
def weights(): return R.choice([[1.0, 0.0, 0.0], [F(R.uniform(0, 1)) for _ in range(3)], [F(R.uniform(0, 0.4)) for _ in range(3)], [F(R.uniform(-1, 1)) for _ in range(3)]])
def bones(): return [0xffff] * 4 if flag(0.08) else [index() for _ in range(4)] if flag(0.7) else [R.randint(0, 5), 0xffff, 0xffff, 0xffff]


def snapshot(at, needs):
    """The snapshot at `at`: mostly every column, `needs` more often than not."""
    n = R.choice([1, 2, 3, 5, 9, 9, 12]) if flag(0.96) else 0; f = {0: [r3(60) for _ in range(n)], BONES: [bones() for _ in range(n)], WEIGHTS: [weights() for _ in range(n)]}
    if flag(0.95): f[21] = [R.choice([[0.0, 0.0, 1.0], [0.0] * 3, r3(1), r3(4)]) for _ in range(n)]
    if flag(0.95): f[3] = [between(0, 20) for _ in range(n)]
    if flag(0.95): f[6] = [[unit() for _ in range(3)] for _ in range(n)]
    if flag(0.95): f[7] = [unit() for _ in range(n)]
    if flag(0.04): del f[R.choice([BONES, WEIGHTS])]
    u.mem_write(at, bytes(0x4000)); u64(at, at + 0x10); s = at + 0x10; i32(s + 0x9e0, n); i32(s + 0x9e8, *[-1] * 49)
    for c, (a, v) in enumerate(f.items()):
        rows, col = 3 if W.col_type(a) == 1 else 1, at + 0x1000 + 0x200 * c
        u64(s + 0x28 + 8 * c, col); u64(s + 0x3a8 + 8 * c, 8 if a == BONES else 4 * rows); i32(s + 0x9e8 + 4 * a, c); i32(s + 0x128 + 4 * c, W.col_type(a))
        for p, x in enumerate(v):
            if a == BONES: u.mem_write(col + 8 * p, struct.pack("<4H", *x)); continue
            for k in range(rows): put(col + (p // 4) * 16 * rows + k * 16 + p % 4 * 4, [x[k] if rows == 3 else x])
    names = [n.swapcase() if flag(0.3) else n for n in (R.choice(NAMES + ["none"]) for _ in range(R.randint(1, 8)))] if flag(0.75) else []
    if names:
        i32(s + 0xb30, len(names)); u64(s + 0xb38, at + 0x3000)
        for i, name in enumerate(names):
            if name: u64(at + 0x3000 + 8 * i, at + 0x3100 + 0x20 * i); u.mem_write(at + 0x3100 + 0x20 * i, name.encode() + b"\0")
    return dict(count=n, fields=f, names=names)


# ---- who has the model on the point
def from_query(uc): W.stack(uc); at = W.stack(uc)[6]; u64(at, now["query"]); W.u.mem_write(at + 8, b"\xff" * 8)
def other(uc):
    if now["other"]: u64(W.reg(uc, UC_X86_REG_R8), now["other"])
    W.ret(uc, 1 if now["other"] else 0)


hook_import(Q + 0x10 + 0xe0, from_query); hook_import(Q + 0x10 + 0x1f0, other)
def from_object(uc): at = W.reg(uc, UC_X86_REG_RDX); u64(at, now["own"]); W.ret(uc, at)
u64(OBJECT, VT); hook_import(VT + 0x10, from_object); hook_import(VT + 0x60, lambda uc: W.ret(uc, 0)); hook_import(VT + 0xb0, lambda uc: W.ret(uc, 0))


def one(cls):
    now.clear(); now.update(tables={}, query=0, own=0, other=0)
    c, w = collection(); B, n = c.BASE, w["n"]; H.heap[0] = HEAP + 0x60_0000; seed_thread(); s = R.choice([1.0, 1.0, unit()])
    cp, at = R.randint(0, 3), R.randint(0, 3); who = R.choice(["query"] * 4 + ["handle"] * 2 + ["object"] * 2 + ["none"]); fresh = who == "object"
    h = W.model(c, w, cp, snapshots=0, now=1 if fresh else 0.35, ancestors=0.12); e = c.CPS + 0xe0 * cp
    if fresh and h["rec"] is None: return None
    if h["rec"] and flag(0.05): h["rec"]["prevTime"] = -1.0; put(e + 0xa4, [-1.0])
    handle, skin = skeleton(0, R.choice([2, 4, 6, 6, 9])); more = None; allow = flag(0.1); byte(ROOM + 0xd058, allow)
    if who == "query": now["query"] = handle
    if who == "handle": u64(e + 0x88, handle)
    if who == "object": now["own"] = handle; u64(e + 0x68, OBJECT); None if "up" in h else u64(e + 0x60, B)
    if flag(0.2) and (who in ("handle", "object") or who == "query" and "up" not in h): now["other"], more = skeleton(1, R.choice([1, 5, 8]))
    k = dict(cls=cls, hit=h, who=who, skin=skin, other=None if allow else more, snapAt=at)
    k["snap"] = snapshot(SNAP, cls); u64(c.CPS + 0xe0 * at + 0x78, SNAP)
    clamp = lambda i: R.choice([i] * 12 + [i, 70 if i == 3 else i, -4 if i == 0 else i]); read = lambda: R.choice([lit(R.randint(0, 20)), lit(R.randint(0, 20)), fin(lo=-3, hi=30)])
    many = dict(m_nSnapshotControlPointNumber=clamp(at), m_nControlPointNumber=clamp(cp), m_bRandom=flag(0.3), m_nRandomSeed=R.choice([0, 0, 7, 900]), m_bSetNormal=flag(0.6), m_bSetRadius=flag(0.6),
                m_nIndexType=R.choice(["SNAPSHOT_INDEX_INCREMENT"] * 2 + ["SNAPSHOT_INDEX_DIRECT"]), m_flReadIndex=read())
    fade = R.choice([0.0, between(0, 3)])
    given = {INIT: lambda: dict(many, m_bRigid=flag(0.2), m_bIgnoreDt=flag(), m_flMinNormalVelocity=R.choice([0.0, between(-90, 90)]), m_flMaxNormalVelocity=R.choice([0.0, between(-90, 90)]),
                                m_flIncrement=R.choice([1.0, 1.0, 2.7, -1.0]), m_nFullLoopIncrement=R.choice([0, 0, 1, 5]), m_nSnapShotStartPoint=R.choice([0, 0, 2, 11, -1]), m_flBoneVelocity=R.choice([0.0, 1.0, between(-2, 2)]),
                                m_flBoneVelocityMax=R.choice([0.0, between(0, 300), 5000.0, -1.0]), m_bCopyColor=flag(0.3), m_bCopyAlpha=flag(0.3)),
             MOVE: lambda: dict(many, m_flIncrement=R.choice([lit(1), lit(1), once(0, 4)]), m_nFullLoopIncrement=R.choice([lit(0), once(0, 3)]), m_nSnapShotStartPoint=R.choice([lit(0), once(0, 14)]), m_flInterpolation=R.choice([lit(1), fin(lo=0, hi=1)])),
             PATH: lambda: dict(**{x: many[x] for x in ("m_nSnapshotControlPointNumber", "m_nControlPointNumber", "m_bSetNormal", "m_bSetRadius")}, m_flTValue=R.choice([lit(0), lit(1), fin(lo=0, hi=1), fin(lo=-0.3, hi=1.4)]), m_flInterpolation=R.choice([lit(1), fin(lo=0, hi=1)])),
             RIGID: lambda: dict(m_bTransformNormals=flag(), m_bTransformRadii=flag(), m_nControlPointNumber=clamp(cp)),
             SKIN: lambda: dict(m_bTransformNormals=flag(), m_bTransformRadii=flag(), m_nControlPointNumber=clamp(cp), m_flLifeTimeFadeStart=fade, m_flLifeTimeFadeEnd=R.choice([0.0, fade, between(1, 6), between(1, 6)]),
                                m_flJumpThreshold=R.choice([100.0, 100.0, 30.0, 9000.0]), m_flPrevPosScale=R.choice([1.0, 0.0, between(-1, 2)]))}[cls]()
    if cls == SKIN:
        w["cps"][cp][7] = [F(x + y) for x, y in zip(w["cps"][cp][0], r3(R.choice([0, 3, 90])))]; put(e + 0xc, w["cps"][cp][7])
        w["cur"][WEIGHTS] = [weights() for _ in range(n)]; c.next = AREA + WEIGHTS * STEP; c.attr(47, 3, w["cur"][WEIGHTS]); u64(B + 0x2d8 + 8 * 47, AREA + 47 * STEP); byte(B + 0x460 + 47, 4)
    ids = [bones() for _ in range(n)]; stream = AREA + BONES * STEP; u.mem_write(stream, b"".join(struct.pack("<4H", *x) for x in ids)); byte(B + 0x460 + BONES, 8)
    if cls in (SKIN, RIGID): k["ids"] = ids
    if cls == RIGID:
        w["cur"][WEIGHTS] = [weights() for _ in range(n)]; w["cur"][15] = [r3(60) for _ in range(n)]
        for a in (15, WEIGHTS): c.next = AREA + a * STEP; c.attr(a, 3, w["cur"][a])
        k["init"] = {2: [r3(9) for _ in range(n)], 3: [between(0, 20) for _ in range(n)], 21: [R.choice([[0.0] * 3, r3(1), r3(4)]) for _ in range(n)]}
        for i, (a, v) in enumerate(k["init"].items()):
            rows, was = 1 if a == 3 else 3, u.mem_read(B + 0x2d8 + 8 * a, 8); c.next = ROOM + 0x10000 + 0x1000 * i; at0 = c.attr(a, rows, v)
            u.mem_write(B + 0x2d8 + 8 * a, bytes(was)); u64(B + 0x4c8 + 8 * a, at0); byte(B + 0x650 + a, 4 * rows)
        if flag(0.05): byte(B + 0x460 + BONES, 0); k["bare"] = True  # no function gave the particles bones
    slots = ready(cls, OBJ, given, B); k.update({q: w[q] for q in ("time", "dt", "prevDt", "prevTime", "sysSeed", "counter", "earlier", "c918", "cps", "n", "first")}, f=given, strength=s, cur={a: list(v) for a, v in w["cur"].items()}, runs=1)
    if cls == INIT:
        k["runs"] = R.choice([1, 1, 2])
        for _ in range(k["runs"]): i32(B + 0x94, 0); call(0x1800a0e60, OBJ, B, 0, n, ((1 << 49) - 1, SEED))
    else: set_xmm_f(2, s); call(slots[34], OBJ, B, 0, SEED)
    k["outs"] = [0, 2, 3, 6, 7, 15, 21, WEIGHTS]; k["res"] = [read_bank(a, n) for a in k["outs"]]; k["drawn"] = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"]
    k["bones"] = [list(struct.unpack("<4H", u.mem_read(stream + 8 * p, 8))) for p in range(n)]; k["start"] = ids
    k["cur"] = {a: v for a, v in k["cur"].items() if a in (0, 2, 3, 4, 6, 7, 8, 11, 15, 16, 21, WEIGHTS)}
    return k


# what the stack holds where C_OP_MovementMoveAlongSkinnedCPSnapshot keeps a point's matrix, before the first
clear = lambda uc, a, size, data: put(W.reg(uc, UC_X86_REG_RBP) + 0xc0, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])
u.hook_add(UC_HOOK_CODE, clear, begin=0x180208a27, end=0x180208a40 - 1)


# ---- coverage: both ways out of every conditional jump
WATCH = {"init": (0x18015d710, 0x18015ee50), "movement": (0x1802067b0, 0x180208000), "skin": (0x1801eb670, 0x1801ebf18), "rigid": (0x1801eaef0, 0x1801eb5bb), "info": (0x1800a3750, 0x1800a3b0a), "mix": (0x1800a3b10, 0x1800a409f), "blend": (0x1800a2b90, 0x1800a2f00), "handle": (0x18004f420, 0x18004f57d)}
ways, last = {}, [None]


def watch():
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    for name, (a, b) in WATCH.items():
        for x in md.disasm(bytes(u.mem_read(a, b - a)), a):
            if x.mnemonic == "ret" and name == "blend": break
            if x.mnemonic[0] == "j" and x.mnemonic != "jmp" and x.op_str.startswith("0x"): ways[x.address] = [name, x.address + x.size, int(x.op_str, 16), set()]
    def step(uc, a, size, data):
        if last[0] is not None: ways[last[0]][3].add(a)
        last[0] = a if a in ways else None
    for a, b in WATCH.values(): u.hook_add(UC_HOOK_CODE, step, begin=a, end=b - 1); E._keep.append(step)


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3]) if len(a) > 3 else 20261224); out, err = [], {}; watch()
    for _ in range(int(a[2]) if len(a) > 2 else 11):
        for cls in a[4].split(",") if len(a) > 4 else (INIT, MOVE, SKIN, RIGID):
            last[0] = None
            try: k = one(cls); k and out.append(k)
            except Exception as x: s = f"{cls} {x!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", err or "")
    for at, (name, on, to, got) in ways.items():
        miss = [("on", on), ("taken", to)]; miss = [q for q, x in miss if x not in got]
        if miss: print("not reached:", name, hex(at), "->", hex(to), "/".join(miss))

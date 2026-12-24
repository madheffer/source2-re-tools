"""The boxes of a control point's model on attr_emu.py's fake collection, for hitbox_cases.py (operators) and fields_h_emu.py
(initializers): the point's record of the last fill (entry +0xa0), its snapshot, the definition's fallbacks, an ancestor
whose particle the point carries, and a query that answers with boxes. particles.dll fills the record itself (0x18004eaf0).
A box in a case is flat: mins, maxs, place, scale, quaternion, bone, volume (web hitbox-case.ts reads it)."""
from attr_emu import *
import attr_emu as A

NOW, CAP = {}, 64
RECS, COLS, KEEP = HEAP + 0xe0_0000, HEAP + 0xe4_0000, HEAP + 0xe8_0000
VEC_COLS = (0, 21, 41, 42, 43)
reg = lambda uc, r: uc.reg_read(r)
stack = lambda uc: struct.unpack("<9Q", uc.mem_read(reg(uc, UC_X86_REG_RSP), 72))
ret = lambda uc, v: uc.reg_write(UC_X86_REG_RAX, v)
some_of = lambda p: R.random() < p


# ---- murmur2 of a name that has a wanted hash: the last four letters are solved for
M, INV, MASK = 0x5bd1e995, pow(0x5bd1e995, -1, 1 << 32), 0xffffffff
def named(want):
    unshift = lambda h, s: h ^ (h >> s) ^ (h >> 2 * s if 2 * s < 32 else 0)
    h = unshift(want, 15); h = h * INV & MASK; h = unshift(h, 13)
    rng = random.Random(want)
    while True:
        s = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz_0123456789") for _ in range(4)); k = int.from_bytes(s.encode(), "little") * M & MASK
        x = (0x31415926 ^ 8) * M & MASK ^ (k ^ k >> 24) * M & MASK; k = h ^ x * M & MASK
        k = k * INV & MASK; k ^= k >> 24; t = (k * INV & MASK).to_bytes(4, "little")
        if all(0x23 <= b < 0x7f and b != 0x5c and not 0x41 <= b <= 0x5a for b in t): return s + t.decode()


NAMES = [named(h) for h in (0x6575c41c, 0xd44ca982, 0x530951e8)]
for at, h in ((0x18065c994, 0x6575c41c), (0x18065c978, 0xd44ca982), (0x18065cbc0, 0x530951e8)): u.mem_write(at, struct.pack("<I", h))  # set behind a thread guard that reads as done here


def quat(p=0.1):
    if some_of(p): return [0.0, 0.0, 0.0, 1.0]
    q = [R.gauss(0, 1) for _ in range(4)]; n = sum(x * x for x in q) ** 0.5
    return [F(x / n) for x in q]


def a_box(near=60, bones=(-1, -1, -1, 3, 0, 0x7fff)):
    lo = r3(9); hi = [F(x + abs(y)) for x, y in zip(lo, r3(30))]
    if some_of(0.05): hi = lo = [0.0] * 3
    return [*lo, *hi, *(r3(near) if some_of(0.95) else [0.0] * 3), R.choice([1.0, 1.0, F(R.uniform(0.3, 3))]), *quat(), R.choice(bones), F(R.uniform(0, 5000))]


def write_box(at, b): put(at, b[:6]); put(at + 0x20, b[6:14]); i32(at + 0x40, b[14]); put(at + 0x44, [b[15]])


def moved(b):
    """The box a step before."""
    return [*b[:6], *(F(x + y) for x, y in zip(b[6:9], r3(R.choice([0, 5, 40])))), b[9], *(quat() if some_of(0.5) else b[10:14]), *b[14:]]


def snapshot(at, bones):
    n = R.choice([0, 1, 3, 4, 7]); boxed = some_of(0.5); f = {0: [r3(60) for _ in range(n)]}
    if boxed:
        f[41] = [r3(9) for _ in range(n)]; f[42] = [[F(x + abs(y)) for x, y in zip(v, r3(30))] for v in f[41]]; f[43] = [r3(180) for _ in range(n)]
        if some_of(0.15): del f[R.choice([41, 42, 43])]
    if some_of(0.6): f[3] = [F(R.uniform(0, 20)) for _ in range(n)]
    if some_of(0.5): f[21] = [R.choice([[0.0, 0.0, 1.0], [0.0, 0.0, -2.0], r3(1), r3(1), r3(4)]) for _ in range(n)]
    if some_of(0.6): f[44] = [R.randint(0, 7) for _ in range(n)]
    if bones: f[14] = [R.choice([-1, 0, 1, 2, 5, 0x7fff]) for _ in range(n)]
    u.mem_write(at, bytes(0x1000)); u64(at, at + 0x10); s = at + 0x10; i32(s + 0x9e0, n); i32(s + 0x9e8, *[-1] * 49)
    for c, (a, v) in enumerate(f.items()):
        rows, col = 3 if a in VEC_COLS else 1, at + 0x1000 + 0x200 * c
        u64(s + 0x28 + 8 * c, col); u64(s + 0x3a8 + 8 * c, 4 * rows); i32(s + 0x9e8 + 4 * a, c); i32(s + 0x128 + 4 * c, col_type(a)); u.mem_write(col, bytes(0x200))
        for p, x in enumerate(v):
            for k in range(rows):
                to = col + (p // 4) * 16 * rows + k * 16 + p % 4 * 4
                i32(to, x) if a in (14, 44) else put(to, [x[k] if rows == 3 else x])
    return dict(count=n, fields=f)


col_type = lambda a: 1 if a in VEC_COLS else 2 if a in (11, 14, 44) else 0


def record(at, i, time, now):
    """A point's record as an earlier fill left it, or (`now`) as this step's first function did."""
    cur, prev = RECS + 0x4000 * i, RECS + 0x4000 * i + 0x2000; n = R.choice([1, 2, 3, 5]); boxes = [a_box() for _ in range(n)]; old = [moved(b) for b in boxes]
    r = dict(time=time, prevTime=F(time - 0.05), count=n, prevCount=n if some_of(0.8) else R.randint(0, n), total=F(R.uniform(0, 9000)), named=now and some_of(0.15), boxes=boxes, prev=old)
    if some_of(0.08): old[0][R.choice([6, 10])] = float("inf")
    u.mem_write(at + 0xa0, bytes(0x40)); put(at + 0xa0, [r["time"], r["prevTime"]]); byte(at + 0xb2, r["named"]); i32(at + 0xb4, CAP); put(at + 0xb8, [r["total"]])
    u.mem_write(at + 0xbc, struct.pack("<hh", n, r["prevCount"])); u64(at + 0xc8, cur); u64(at + 0xd0, prev)
    for a, l in ((cur, boxes), (prev, old)):
        for k, b in enumerate(l): write_box(a + 0x50 * k, b)
    r["prev"] = [[None if x == float("inf") else x for x in b] for b in old]  # JSON has no infinity
    return r


def model(c, w, cp, snapshots=0.35, now=0.2, ancestors=0.15):
    """Everything the hitbox functions find on control point cp; the case's `hit`."""
    B, at = c.BASE, c.CPS + 0xe0 * cp; u.mem_write(RECS, bytes(0x1_0000)); t = w["time"]; h = dict(cp=cp)
    for i in range(64): u.mem_write(c.CPS + 0xe0 * i + 0x60, bytes(0x30)); u.mem_write(c.CPS + 0xe0 * i + 0xa0, bytes(0x40)); u64(c.CPS + 0xe0 * i + 0xc8, RECS + 0x8000); u64(c.CPS + 0xe0 * i + 0xd0, RECS + 0xa000); i32(c.CPS + 0xe0 * i + 0xb4, CAP)
    h["rec"] = record(at, 0, *((t, True) if some_of(now) else (F(t - w["dt"]), False))) if some_of(0.9) else None
    u64(B + 0x1d8, Q); i32(B + 0x164, 64); h["may"] = [some_of(0.9) for _ in range(3)]
    for k in range(3): byte(DEF + 0x359 + k, h["may"][k])
    like = lambda n: [moved(b) for b in h["rec"]["boxes"]] if h["rec"] and some_of(0.7) else [a_box() for _ in range(n)]
    if some_of(0.65): h["hitboxes"] = [[*b[:14], -1, 1.0] for b in like(R.choice([1, 2, 4]))]
    if some_of(0.9): h["bones"] = like(R.choice([1, 2, 6]))
    if some_of(0.2): h["hulls"] = like(1)
    if some_of(0.7): h["render"] = a_box()
    if some_of(snapshots): h["snap"] = snapshot(COLS, some_of(0.5)); u64(at + 0x78, COLS)
    if some_of(ancestors):
        O = PARENT; u.mem_write(O, bytes(0x800)); u64(O + 0x168, O + 0x800); u64(O + 0x170, O + 0x1000); i32(O + 0x164, 64); u.mem_write(O + 0x800, bytes(range(64))); u.mem_write(O + 0x1000, bytes(0xe0 * 64))
        u64(O, KEEP); u64(O + 0x18, DEFP); u64(O + 0x1d8, Q); put(O + 0x50, [t]); byte(O + 0x8c0, 0x20); u64(B + 0x28, O); u64(at + 0x60, O); e = O + 0x1000 + 0xe0 * cp; u64(e + 0x60, O)
        h["up"] = record(e, 1, F(t - w["dt"]), False)
        if some_of(0.3): h["upSnap"] = snapshot(COLS + 0x4000, some_of(0.5)); u64(e + 0x78, COLS + 0x4000)
    NOW.clear(); NOW.update(h)
    return h


hook_import(KEEP + 0x58, lambda uc: ret(uc, struct.unpack("<Q", uc.mem_read(reg(uc, UC_X86_REG_RCX) + 0x28, 8))[0]))  # the collection above


# ---- the query, and the hitbox records its answer goes with
def hitboxes(uc):
    st = stack(uc); l = NOW.get("hitboxes", [])
    for i, b in enumerate(l): put(st[6] + 0x20 * i, b[6:14])
    ret(uc, len(l))


def boxes(uc, l, at):
    for i, b in enumerate(l): write_box(at + 0x50 * i, b)
    ret(uc, len(l))


def bounds(uc, lo, hi, b): put(lo, b[:3]); put(hi, b[3:6])
EMPTY = [0.0] * 9 + [1.0, 0.0, 0.0, 0.0, 1.0]


def render(uc): b, st = NOW.get("render", EMPTY), stack(uc); bounds(uc, reg(uc, UC_X86_REG_R9), st[5], b); put(st[6], b[6:14])


for slot, answer in ((0x58, hitboxes), (0x68, lambda uc: boxes(uc, NOW.get("bones", []), stack(uc)[5])),
                     (0x70, lambda uc: boxes(uc, NOW.get("hulls", []), struct.unpack("<Q", uc.mem_read(reg(uc, UC_X86_REG_R9) + 0x28, 8))[0])), (0x1c0, render),
                     (0x78, lambda uc: bounds(uc, reg(uc, UC_X86_REG_R9), stack(uc)[5], NOW.get("bounds", EMPTY))), (0xe0, lambda uc: None), (0xe8, lambda uc: ret(uc, 0)),
                     (0x1c8, lambda uc: put(reg(uc, UC_X86_REG_R9), [NOW.get("water", 0.0)]))): hook_import(Q + 0x10 + slot, answer)


KEPT = []
def stub(at, fn):
    """The function at `at` does `fn` and returns."""
    def hook(uc, a, size, data):
        fn(uc); sp = reg(uc, UC_X86_REG_RSP); uc.reg_write(UC_X86_REG_RSP, sp + 8); uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
    u.hook_add(UC_HOOK_CODE, hook, begin=at, end=at); KEPT.append(hook)


stub(0x18037eb50, lambda uc: ret(uc, reg(uc, UC_X86_REG_RDX) & 0xffffffff))  # the set's i-th hitbox, its bounds, as mins and maxs
stub(0x18037e9f0, lambda uc: ret(uc, reg(uc, UC_X86_REG_RCX)))
stub(0x180397e50, lambda uc: put(reg(uc, UC_X86_REG_RDX), NOW["hitboxes"][reg(uc, UC_X86_REG_RCX)][:6]))
TYPES = HEAP + 0xec_0000
u64(0x180655c60, TYPES); u64(TYPES, TYPES + 0x10); hook_import(TYPES + 0x10 + 0x120, lambda uc: ret(uc, col_type(reg(uc, UC_X86_REG_RDX) & 0xffffffff)))
MODELS = TYPES + 0x800
u64(0x180655b10, MODELS); u64(MODELS, MODELS + 0x10); hook_import(MODELS + 0x10 + 0x128, lambda uc: ret(uc, 1))


def realloc(uc): old, n = reg(uc, UC_X86_REG_RDX), reg(uc, UC_X86_REG_R8); uc.mem_write(H.heap[0], bytes(uc.mem_read(old, n)) if old else bytes(n)); ret(uc, H.heap[0]); H.heap[0] += (n + 0x1f) & ~0xf
def alloc(uc): ret(uc, H.heap[0]); H.heap[0] += (reg(uc, UC_X86_REG_RDX) + 0x1f) & ~0xf
import shape_emu as H
hook_import(H.MA + 0x20 + 0x10, realloc); hook_import(H.MA + 0x20 + 8, alloc)
def insert(uc): n = reg(uc, UC_X86_REG_R9) & 0xffffffff; uc.mem_write(reg(uc, UC_X86_REG_RCX) + 8, bytes(uc.mem_read(reg(uc, UC_X86_REG_R8), n)) + b"\0")
def lower(uc): at = reg(uc, UC_X86_REG_RCX) + 8; uc.mem_write(at, bytes(uc.mem_read(at, 0x80)).lower())
P.parse_data_directories([1])
for name, fn in (("Insert@CBufferString@@QEAAPEBDHPEBDH_N", insert), ("ToLowerFast@CBufferString", lower), ("Purge@CBufferString", lambda uc: None)):  # of a string that lies in the object
    for i in (i for e in P.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name and name in i.name.decode()): hook_import(i.address, fn)
SET = lambda: R.choice(["default", "default", "", *NAMES])
TARGET = dict(type=2, turn=True, cp=0, max=0, grow=0.0)

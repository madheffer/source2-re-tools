"""Run what particles_20261124.dll's C_OP_RenderModels does with the control points its models carry in unicorn, on random models: the
points of one particle (0x1802e1080: the choice of the points, the box record 0x18004eaf0 with the hitbox sets, hitboxes and
bones of an animated object, the attachment's place 0x18037e890 and the point's new frame), and an attachment's matrix
alone (0x18037e180) with one to three bones (a model's record holds three; a fourth turn would overwrite the weights). Writes the inputs and the result bits for model-points.test.ts.

    python model_points_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES = the folder holding the 20261124 dlls)

- the renderer's wrapper, the object and the model are structures written here; the dll's look-ups of a bone by its name's
  hash (0x18037c4d0) and its cast to an animated object (0x18042b4a8) are answered here;
- the bones' world matrices and the object's bounds come out of scenesystem's own code (scene_model_emu.py).
"""
import json, sys
from attr_emu import *
import attr_emu as A
import scene_model_emu as S



def hash_of(name):
    """tier0's murmur2 of the lower-case name, seed 0x31415926."""
    d, m = name.lower().encode(), 0x5bd1e995; h = 0x31415926 ^ len(d)
    while len(d) >= 4: k = int.from_bytes(d[:4], "little") * m & 0xffffffff; h = h * m & 0xffffffff ^ (k ^ k >> 24) * m & 0xffffffff; d = d[4:]
    if d: h = (h ^ int.from_bytes(d, "little")) * m & 0xffffffff
    h = (h ^ h >> 13) * m & 0xffffffff
    return h ^ h >> 15


reg = lambda uc, r: uc.reg_read(r)
ret = lambda uc, v: uc.reg_write(UC_X86_REG_RAX, v)
some_of = lambda p: R.random() < p
stack = lambda uc: struct.unpack("<9Q", uc.mem_read(reg(uc, UC_X86_REG_RSP), 72))
W, MODEL, BONES, RECS, LISTS = HEAP + 0xa0_0000, HEAP + 0xa1_0000, HEAP + 0xa8_0000, HEAP + 0xe0_0000, HEAP + 0xb0_0000
NOW, KEPT, CAP = {}, [], 64


def stub(at, fn):
    def hook(uc, a, size, data):
        fn(uc); sp = reg(uc, UC_X86_REG_RSP); uc.reg_write(UC_X86_REG_RSP, sp + 8); uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
    u.hook_add(UC_HOOK_CODE, hook, begin=at, end=at); KEPT.append(hook)


stub(0x18037c4d0, lambda uc: ret(uc, NOW["names"].get(reg(uc, UC_X86_REG_RDX) & 0xffffffff, -1) & 0xffffffff))
stub(0x18042b4a8, lambda uc: ret(uc, reg(uc, UC_X86_REG_RCX)))
VT, OBJECT, HANDLE = W + 0x100, W + 0x800, W + 0x40
def handle(uc): ret(uc, HANDLE + 8); u64(HANDLE + 8, HANDLE + 0x10)
for slot, fn in ((0x10, handle), (0x60, lambda uc: ret(uc, NOW["mask"])), (0xb0, lambda uc: ret(uc, OBJECT)), (0xb8, lambda uc: ret(uc, OBJECT))): hook_import(VT + slot, fn)
SCENE = W + 0x400
u64(0x180655bf0, SCENE); u64(SCENE, SCENE + 0x10)
def world_bounds(uc): b = NOW["world"]; put(reg(uc, UC_X86_REG_R8), b[:3]); put(reg(uc, UC_X86_REG_R9), b[3:])
hook_import(SCENE + 0x10 + 0xf0, world_bounds)
# a point without an object: the host knows no model, and gives the bounds the collection's query (vf 0x1c0) would
hook_import(Q + 0x10 + 0x58, lambda uc: ret(uc, 0))
hook_import(Q + 0x10 + 0xe0, lambda uc: None)
hook_import(Q + 0x10 + 0x68, lambda uc: ret(uc, 0)); hook_import(Q + 0x10 + 0x70, lambda uc: ret(uc, 0))
def render(uc): b, st = NOW["host"], stack(uc); put(reg(uc, UC_X86_REG_R9), b[:3]); put(st[5], b[3:6]); put(st[6], b[6:])
hook_import(Q + 0x10 + 0x1c0, render)
hook_import(0x180467988, lambda uc: ret(uc, 0))  # is the log on: no
for slot, name, n in ((0x180467278, "V_expf", 1), (0x180467280, "V_logf", 1), (0x1804677c8, "V_cosf", 1), (0x1804677d8, "V_sinf", 1), (0x1804674e0, "V_atan2f", 2)):
    fn = getattr(A._t0, name); fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float] * n
    hook_import(slot, lambda uc, fn=fn, n=n: set_xmm_f(0, fn(*[xmm_f(i) for i in range(n)])))
SIZES = {}
def give(uc, n): SIZES[H.heap[0]] = n; ret(uc, H.heap[0]); H.heap[0] += (n + 0x1f) & ~0xf
def realloc(uc): old, n = reg(uc, UC_X86_REG_RDX), reg(uc, UC_X86_REG_R8); uc.mem_write(H.heap[0], bytes(uc.mem_read(old, n)) if old else bytes(n)); give(uc, n)
hook_import(H.MA + 0x20 + 0x10, realloc); hook_import(H.MA + 0x20 + 8, lambda uc: give(uc, reg(uc, UC_X86_REG_RDX)))
hook_import(H.MA + 0x20 + 0x88, lambda uc: ret(uc, SIZES[reg(uc, UC_X86_REG_RDX)]))
def insert(uc): n = reg(uc, UC_X86_REG_R9) & 0xffffffff; uc.mem_write(reg(uc, UC_X86_REG_RCX) + 8, bytes(uc.mem_read(reg(uc, UC_X86_REG_R8), n)) + b"\0")
def lower(uc): at = reg(uc, UC_X86_REG_RCX) + 8; uc.mem_write(at, bytes(uc.mem_read(at, 0x80)).lower())
P.parse_data_directories([1])
for name, fn in (("Insert@CBufferString@@QEAAPEBDHPEBDH_N", insert), ("ToLowerFast@CBufferString", lower), ("Purge@CBufferString", lambda uc: None)):  # of a string that lies in the object
    for i in (i for e in P.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name and name in i.name.decode()): hook_import(i.address, fn)
u.mem_write(0x18065c980, struct.pack("<I", hash_of("default")))


def quat(p=0.15):
    if some_of(p): return [0.0, 0.0, 0.0, 1.0]
    q = [R.gauss(0, 1) for _ in range(4)]; n = sum(x * x for x in q) ** 0.5
    return [F(x / n) for x in q]


scale = lambda: R.choice([1.0, 1.0, F(R.uniform(0.2, 4))])
def root():
    """An object's matrix: the scene system's own product of a place and a turn."""
    return S.world([[-1, *r3(300), scale(), *quat()]], [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0])


def attachment(n, top, bones=(-1, -2)):
    pick = lambda: R.choice(bones) if some_of(0.2) else R.randint(0, top - 1)
    w = [F(R.uniform(0, 1)) for _ in range(n)]
    if some_of(0.3): w[R.randrange(n)] = 0.0
    if n and some_of(0.5): t = sum(w) or 1.0; w = [F(x / t) for x in w]
    q = quat(); near = some_of(0.4)
    turns = [q if near and some_of(0.7) else quat() for _ in range(n)]
    return dict(bones=[pick() for _ in range(n)], weights=w, turns=[[-x for x in t] if some_of(0.2) else t for t in turns], offsets=[r3(40) for _ in range(n)], ignore=some_of(0.3))


def one_matrix():
    nb = R.randint(1, 5); bones = [[R.randint(-1, i - 1) if i else -1, *r3(30), scale(), *quat()] for i in range(nb)]; o = root(); world = S.world(bones, o)
    a = attachment(R.choice([1, 1, 2, 2, 3, 3]), nb); at = LISTS; n = len(a["bones"]); u.mem_write(at, bytes(0x400))
    i32(at, *a["bones"]); put(at + 0x20, a["weights"]); put(at + 0x40, sum(a["offsets"], [])); put(at + 0x80, sum(a["turns"], [])); put(BONES, world); put(at + 0x200, [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0])
    call(0x18037e180, n, at, at + 0x20, at + 0x40, (at + 0x80, BONES, at + 0x200, at + 0x300, a["ignore"]))
    return dict(kind="matrix", tree=bones, object=o, world=world, at=a, res=get(at + 0x300, 12))


NAMES = ["primary", "muzzle_flash", "eyes", "Weapon_Hand_R"]
SETS = ["default", "body", "Head", "cs2"]
def hitbox(nb):
    lo = r3(9); shape = R.choice([0, 0, 1, 2, 2]); hi = lo if some_of(0.1) else [F(x + abs(y)) for x, y in zip(lo, r3(20))] if some_of(0.7) else r3(9)
    return dict(bone=R.randint(-1, nb), shape=shape, mins=lo, maxs=hi, radius=F(R.uniform(0.1, 6)))


def one_points():
    c, _, w = world(); B, t = c.BASE, F(R.uniform(1, 9)); c.time(t)
    nb = R.choice([1, 2, 4, 9]); bones = [[R.randint(-1, i - 1) if i else -1, *r3(30), scale(), *quat()] for i in range(nb)]; o = root(); mats = S.world(bones, o)
    meshes = [dict(mask=R.choice([1, 2, 3, 4, 7]), sets=[dict(name=n, boxes=[hitbox(nb) for _ in range(R.choice([0, 1, 2, 4]))]) for n in R.sample(SETS, R.randint(0, 3))]) for _ in range(R.randint(1, 3))]
    atts = [dict(name=n, **attachment(R.choice([1, 1, 2, 3]), nb)) for n in R.sample(NAMES, R.randint(0, 3))]
    lo = r3(40); seq = [*lo, *(F(x + abs(y)) for x, y in zip(lo, r3(90)))]
    host = [*r3(9), *r3(30), *r3(60), scale(), *quat()]
    NOW.clear(); NOW.update(names={0x1000 + i: i for i in range(nb)}, mask=R.choice([1, 2, 3, 7, 8]), world=S.bounds(o, seq), host=host)
    u.mem_write(W, bytes(0x100)); u64(W, VT); u64(HANDLE + 0x10, MODEL); i32(HANDLE + 0x30, 1); u.mem_write(OBJECT, bytes(0x200)); put(OBJECT + 0x30, o); u64(OBJECT + 0xd8, BONES); put(BONES, mats)
    u.mem_write(MODEL, bytes(0x2_0000)); at = [MODEL + 0x1000]
    def room(n): r = at[0]; at[0] += (n + 0x1f) & ~0xf; return r
    i32(MODEL + 0x178, nb); i32(MODEL + 0x70, len(meshes)); l, k = room(0x40), room(0x40); u64(MODEL + 0x78, l); u64(MODEL + 0x90, k)
    for i, m in enumerate(meshes):
        p, s = room(0x200), room(0x48 * 4); u64(l + 8 * i, p); u64(k + 8 * i, m["mask"]); i32(p + 0x174, len(m["sets"])); i32(p + 0x164, len(m["sets"])); u64(p + 0x168, s)
        for j, x in enumerate(m["sets"]):
            h = room(0x70 * 5); y = s + 0x48 * j; i32(y + 0x28, len(x["boxes"])); u64(y + 0x30, h); u.mem_write(y + 0x20, struct.pack("<I", hash_of(x["name"])))
            for q, b in enumerate(x["boxes"]): z = h + 0x70 * q; put(z + 0x18, b["mins"] + b["maxs"] + [b["radius"]]); i32(z + 0x34, 0x1000 + b["bone"]); byte(z + 0x3c, b["shape"])
    a = room(0x30 * 4); i32(MODEL + 0x2d0, len(atts)); u64(MODEL + 0x2d8, a)
    for i, x in enumerate(atts):
        e, p, n = a + 0x30 * i, room(0x100), len(x["bones"]); u.mem_write(e, struct.pack("<I", hash_of(x["name"]))); u64(e + 8, p); i32(e + 0x10, *x["bones"]); put(e + 0x1c, x["weights"])
        put(p + 0x20, sum(x["turns"], [])); put(p + 0x50, sum(x["offsets"], [])); byte(p + 0x83, n); byte(p + 0x84, x["ignore"])
    # the points: which particle each carries, and whose
    ids = [R.randint(0, 5) for _ in range(w["n"])]; p = R.randrange(w["n"]); ida = c.attr(11, 1, [0] * w["n"])
    for i, v in enumerate(ids): i32(ida + 4 * i, v)
    i32(B + 0x164, 63); u64(B + 0x28, 0); u64(B + 0x1d8, Q); u.mem_write(c.MAP, bytes(range(64)))
    may = [some_of(0.9) for _ in range(3)]; DEF_AT = struct.unpack("<Q", u.mem_read(struct.unpack("<Q", u.mem_read(B + 0x18, 8))[0], 8))[0]
    for i in range(3): byte(DEF_AT + 0x359 + i, may[i])
    carried = []
    for i in range(64):
        e = c.CPS + 0xe0 * i; c.cp(i, [F(i), 0.0, 0.0]); u.mem_write(e + 0x60, bytes(0x80)); i32(e + 0xb4, CAP); u64(e + 0xc8, RECS + 0x2000 * i); u64(e + 0xd0, RECS + 0x2000 * i + 0x1000)
        if some_of(0.8):
            who = R.choice([0, 0, 0, 0, 1]); mine = ids[p] if some_of(0.7) else R.randint(0, 5); has = some_of(0.85)
            u64(e + 0x60, c.BASE if not who else HEAP + 0x90_0000); u64(e + 0x68, W if has else 0); i32(e + 0x70, mine); carried.append([i, who, has, mine])
    u.mem_write(RECS, bytes(0x2000 * 64))
    recs = [dict(first=R.choice([-2, 0, 1, 5, 9, 61]), count=R.choice([0, 1, 1, 2, 4, 6]), attachment=R.choice([None, *NAMES, *NAMES]), set=R.choice([None, None, "", *SETS, "none"])) for _ in range(R.choice([1, 1, 2]))]
    s = LISTS + 0x1000; u.mem_write(LISTS, bytes(0x2000)); i32(LISTS + 0x18, len(recs)); u64(LISTS + 0x20, LISTS + 0x100)
    for i, r in enumerate(recs):
        z = LISTS + 0x100 + 0x20 * i; i32(z, r["first"], r["count"]); u.mem_write(z + 8, struct.pack("<I", hash_of(r["attachment"]) if r["attachment"] else 0))
        if r["set"] is not None: u.mem_write(s + 0x40 * i, r["set"].encode() + b"\0"); u64(z + 0x10, s + 0x40 * i)
    H.heap[0] = HEAP + 0x60_0000
    call(0x1802e1080, 0, B, LISTS, W, (p,))
    out = []
    for i in range(64):
        e = c.CPS + 0xe0 * i; filled = get(e + 0xa0, 1)[0] != 0; n = struct.unpack("<h", u.mem_read(e + 0xbc, 2))[0]; cur = struct.unpack("<Q", u.mem_read(e + 0xc8, 8))[0]
        frame = get(e, 3) + get(e + 0x18, 9)
        if filled or frame != [U32(i), 0, 0, *map(U32, (1, 0, 0, 0, 0, 1, 0, 1, 0))]: out.append(dict(cp=i, frame=frame, total=get(e + 0xb8, 1)[0], filled=filled, boxes=[get(cur + 0x50 * j, 6) + get(cur + 0x50 * j + 0x20, 10) for j in range(n if filled else 0)]))
    return dict(kind="points", time=t, tree=bones, object=o, world=mats, mask=NOW["mask"], meshes=meshes, atts=atts, seq=seq, host=host, may=may, id=ids[p], carried=carried, points=recs, res=out)


def one_bounds():
    o, lo = root(), r3(60); b = [*lo, *(F(x + abs(y)) for x, y in zip(lo, r3(120)))]
    return dict(kind="bounds", object=o, bounds=b, res=[U32(x) for x in S.bounds(o, b)])


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3]) if len(a) > 3 else 20261223); out, err = [], {}
    for i in range(int(a[2]) if len(a) > 2 else 60):
        for fn in (one_matrix, one_points, one_points, one_bounds):
            try: out.append(fn())
            except Exception as e: s = f"{fn.__name__} {e!r} rip {u.reg_read(UC_X86_REG_RIP):x} from {struct.unpack("<Q", u.mem_read(u.reg_read(UC_X86_REG_RSP), 8))[0]:x} {S.s.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", sum(len(c["res"]) for c in out if c["kind"] == "points"), "points", err or "")

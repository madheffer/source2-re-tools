"""C_INIT_CreateOnModel with m_bUseMesh: particles 0x18012b550 itself in unicorn, on op2_emu.py's collection and hitbox_world.py's
boxes. The model on the point is given (0x1800a1200 is answered); meshes, draws, remap tables, inverse binds and the point's record
lie in memory as the dll reads them. RandomInt / RandomFloat are tier0's own, seeded per case. For create-on-mesh-dll.test.ts.

    python mesh_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES and SCHEMA as for op2_emu.py)

It prints which conditional jumps of the function no case took both ways."""
from op2_emu import *
from op2_emu import R, F, r3, once, lit
import hitbox_world as W
from op2_cases import flag

CLS, FN, END = "C_INIT_CreateOnModel", 0x18012b550, 0x18012c69c
ROOM = HEAP + 0xee_0000
HANDLE, MODEL, NEXT = ROOM, ROOM + 0x100, [0]
OUT = (0, 2, 14, 15, 21, 32)  # place, previous place, box number, place in the box, normal, bone weights
BONES, WEIGHTS = 31, 32
now = {}


def room(n): at = NEXT[0]; NEXT[0] += (n + 0x1f) & ~0xf; assert NEXT[0] < ROOM + 0x1_8000; return at


def draw(remap):
    """One draw call: corners, blend data (twelve bones and weights a corner, or none) and triangles."""
    n, t = R.randint(3, 6), R.choice([1, 1, 2, 5]); at = {}
    pos = [r3(R.choice([5, 60])) for _ in range(n)]; tris = [R.choice([R.sample(range(n), 3), R.sample(range(n), 3), [0, 0, 0]] if flag(0.1) else [R.sample(range(n), 3)]) for _ in range(t)]
    at["p"] = room(0x48 * n); u.mem_write(at["p"], bytes(0x48 * n)); [put(at["p"] + 0x48 * i, p) for i, p in enumerate(pos)]
    at["i"] = room(12 * t); i32(at["i"], *sum(tris, [])); blend = None
    if flag(0.85):
        def row():
            k = R.choice([1, 2, 3, 4, 4, 6]); w = [R.random() for _ in range(k)]; s = sum(w)
            return [[R.randrange(len(remap) or 4) for _ in range(12)], [F(x / s) for x in w] + [0.0] * (12 - k)]
        blend = [row() for _ in range(n)]
        if flag(0.05): blend[0][1] = [0.0] * 12
        if flag(0.05): blend[-1][1][0] = 0.0
        at["b"] = room(0x48 * n)
        for i, (b, w) in enumerate(blend): u.mem_write(at["b"] + 0x48 * i, struct.pack("<12H", *b)); put(at["b"] + 0x48 * i + 0x18, w)
    d = struct.pack("<IIQQQ", t, 0, at["p"], at.get("b", 0), at["i"])
    return dict(pos=pos, tris=tris, blend=blend and [[b[:4], w[:4]] for b, w in blend]), d.ljust(0x70, b"\0")


def model(count):
    """The model of the case: some meshes with some draws; its remap tables one behind the other."""
    NEXT[0] = ROOM + 0x1000; u.mem_write(ROOM, bytes(0x1000)); u64(HANDLE, MODEL); i32(HANDLE + 0x20, 1)
    tables = flag(0.85); m = R.choice([1, 1, 2, 3]); meshes, offsets, flat, ptrs = [], [], [], room(8 * 3)
    for i in range(m):
        remap = [R.randrange(count) for _ in range(R.randint(1, 5))] if tables else []
        offsets.append(len(flat)); flat += remap
        if flag(0.08): u64(ptrs + 8 * i, 0); continue
        ds = [draw(remap) for _ in range(R.choice([0, 1, 1, 2]))]; body = room(0x210); u.mem_write(body, bytes(0x210)); at = room(0x70 * max(1, len(ds)))
        for k, (_, raw) in enumerate(ds): u.mem_write(at + 0x70 * k, raw)
        i32(body + 0x200, len(ds)); u64(body + 0x208, at); u64(ptrs + 8 * i, body)
        meshes += [dict(d, remap=remap if tables else None) for d, _ in ds]
    i32(MODEL + 0x70, m); u64(MODEL + 0x78, ptrs)
    if tables:
        a, b = room(2 * len(flat)), room(2 * m); u.mem_write(a, struct.pack("<%dH" % len(flat), *flat)); u.mem_write(b, struct.pack("<%dH" % m, *offsets))
        u64(MODEL + 0x228, a); i32(MODEL + 0x238, m); u64(MODEL + 0x240, b)
    inverse = [[*r3(40), R.choice([1.0, 1.0, F(R.uniform(0.3, 3))]), *W.quat()] for _ in range(count)]; at = room(0x20 * count); u64(MODEL + 0x130 + 0xe0, at)
    for i, x in enumerate(inverse): put(at + 0x20 * i, x)
    return meshes, inverse


def input_of(uc):
    at = W.reg(uc, UC_X86_REG_RCX); u.mem_write(at, struct.pack("<6Q", W.reg(uc, UC_X86_REG_RDX), W.reg(uc, UC_X86_REG_R8), 0, 0, 0, HANDLE if now["model"] else 0)); W.ret(uc, at)
W.stub(0x1800a1200, input_of)
RI, RF, RS = T0.RandomInt, T0.RandomFloat, T0.RandomSeed
RF.restype, RF.argtypes, RI.argtypes, RS.argtypes = ctypes.c_float, [ctypes.c_float] * 2, [ctypes.c_int] * 2, [ctypes.c_int]
P.parse_data_directories([1])
for x in (i for e in P.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name):
    if x.name == b"RandomInt": hook_import(x.address, lambda uc: W.ret(uc, RI(*[ctypes.c_int(W.reg(uc, r) & 0xffffffff).value for r in (UC_X86_REG_RCX, UC_X86_REG_RDX)]) & 0xffffffff))
    if x.name == b"RandomFloat": hook_import(x.address, lambda uc: set_xmm_f(0, RF(xmm_f(0), xmm_f(1))))


def one(i):
    c, w = collection(); B, n = c.BASE, w["n"]; H.heap[0] = HEAP + 0x60_0000; seed_thread(); cp = R.randint(0, 3)
    h = W.model(c, w, cp, snapshots=0, now=1, ancestors=0)
    if h["rec"] is None: return None
    now["model"] = flag(0.97); meshes, inverse = model(h["rec"]["count"])
    f = dict(m_bUseMesh=True, m_flShellSize=R.choice([lit(1), lit(1), lit(4), once(0, 9)]), m_modelInput={"m_nType": 3, "m_nControlPoint": cp})
    ready(CLS, OBJ, f, B); i32(SEED + 0x180, 1234); i32(OBJ + 0x1278 + 0x88, 0x180)  # the shell's seed behind the class' own state (fields_h_emu.py slot)
    stream = AREA + BONES * STEP; u.mem_write(stream, b"\x07\0" * 4 * n); byte(B + 0x460 + BONES, 8)
    mask = (1 << 49) - 1 if flag(0.7) else R.getrandbits(49) | 1; first = R.randrange(n); count = R.randint(1, n - first)
    RS(i + 1); ok = call(FN, OBJ, B, first, count, (mask, SEED)) & 0xff
    k = {q: w[q] for q in ("time", "dt", "prevDt", "prevTime", "sysSeed", "counter", "earlier", "c918", "cps", "n")}
    k.update(f=f, seed=i + 1, hit=h, meshes=meshes if now["model"] else None, inverse=inverse, mask=str(mask), first=first, count=count, ok=ok, strength=1, cur={})
    if ok: k.update(res={a: read_bank(a, n)[first:first + count] for a in OUT}, bones=[list(struct.unpack("<4H", u.mem_read(stream + 8 * p, 8))) for p in range(first, first + count)])
    return k


ways, last = {}, [None]
def step(uc, a, size, data):
    if last[0] is not None: ways[last[0]][2].add(a)
    last[0] = a if a in ways else None
for x in Cs(CS_ARCH_X86, CS_MODE_64).disasm(bytes(u.mem_read(FN, END - FN)), FN):
    if x.mnemonic[0] == "j" and x.mnemonic != "jmp" and x.op_str.startswith("0x"): ways[x.address] = [x.address + x.size, int(x.op_str, 16), set()]
u.hook_add(UC_HOOK_CODE, step, begin=FN, end=END - 1)

if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3]) if len(a) > 3 else 20261224); out, err = [], {}
    for i in range(int(a[2]) if len(a) > 2 else 60):
        last[0] = None
        try: k = one(i); k and out.append(k)
        except Exception as x: s = f"{x!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases,", sum(k["ok"] for k in out), "on the mesh", err or "")
    for at, (on, to, got) in ways.items():
        miss = [q for q, x in (("on", on), ("taken", to)) if x not in got]
        if miss: print("not reached:", hex(at), "->", hex(to), "/".join(miss))

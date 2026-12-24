"""Run any operator, pre-emission operator or force of particles 20261124 by its class name in unicorn, on a fake collection that
has every attribute: the fields are written at the offsets of the class' own schema (tools/re/schema_dump.py's
out/schema_particles.json; SCHEMA overrides the path), what the dll reads and writes is recorded by itself. The cases of
operators2-dll.test.ts; op2_cases.py says what fields each class gets.

    python op2_emu.py <out.json> [rounds] [seed] [class,class..]   (HAMMER_BINARIES = the folder holding particles / tier0 20261124)

- the post-load (vf 0x30) and the context init (vf 0x58) run first;
- every rcpps / rsqrtps (packed and scalar) of the dll runs natively, by an int3 (and nops) in its place;
- what an operator kills is read from the list it hands to 0x1800372f0 (or to the removal 0x18004cf20 itself), which does nothing here.
"""
import re, tempfile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_MEM
from op_emu import *
import op_emu as O
import attr_emu as A
import emu_base as E
from unicorn import UC_HOOK_INTR, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = json.load(open(os.environ.get("SCHEMA") or os.path.join(HERE, "..", "out", "schema_particles.json")))
WEB = json.load(open(os.path.join(HERE, "..", "..", "..", "web", "src", "data", "particle_schema.json")))
CLASSES = {c["name"]: c for lib in SCHEMA["libs"] for c in lib["classes"]}
ENUMS = {n: dict((i[0], i[1]) for i in e["items"]) for n, e in WEB["enums"].items()}
VEC, INT = {0, 2, 6, 15, 17, 21, 22, 30, 32, 41, 42, 43, 48}, {11, 14, 33, 44, 45, 46, 47}
AREA, STEP, KIDS = Collection.ATTRS, 0x800, HEAP + 0xb0_0000


# ---- rcpps / rsqrtps
def estimates():
    """Every rcpps / rcpss / rsqrtps / rsqrtss of the dll, found once and kept in the temp folder."""
    keep = os.path.join(tempfile.gettempdir(), "particles_20261124_estimates.json")
    if os.path.exists(keep): return json.load(open(keep))
    P.parse_data_directories([3]); md, out = Cs(CS_ARCH_X86, CS_MODE_64), []
    for e in P.DIRECTORY_ENTRY_EXCEPTION:
        a, b = e.struct.BeginAddress, e.struct.EndAddress
        if not re.search(rb"\x0f[\x52\x53]", img[a:b]): continue
        out += [x.address for x in md.disasm(img[a:b], PB + a) if x.mnemonic in ("rcpps", "rcpss", "rsqrtps", "rsqrtss")]
    out = sorted(set(out)); json.dump(out, open(keep, "w")); return out


def native_estimates():
    md, at, names = Cs(CS_ARCH_X86, CS_MODE_64), {}, {f"xmm{i}": i for i in range(16)}
    md.detail = True; fns = {}
    for op in (0x52, 0x53):
        code, p = bytes([0x0F, 0x10, 0x01, 0x0F, op, 0xC0, 0x0F, 0x11, 0x02, 0xC3]), E._stubs + 3072 + 16 * (op - 0x52)
        ctypes.memmove(p, code, len(code)); fns[op] = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(p)
    regs = {n: getattr(__import__("unicorn.x86_const", fromlist=["x"]), "UC_X86_REG_" + n.upper()) for n in "rax rbx rcx rdx rsi rdi rbp rsp r8 r9 r10 r11 r12 r13 r14 r15".split()}
    for a in estimates():
        x = next(md.disasm(bytes(img[a - PB:a - PB + 16]), a)); d, s = x.operands; mem = None
        if s.type == X86_OP_MEM: mem = (regs.get(x.reg_name(s.mem.base)), regs.get(x.reg_name(s.mem.index)), s.mem.scale, s.mem.disp + (a + x.size if x.reg_name(s.mem.base) == "rip" else 0))
        at[a] = (fns[0x52 if "sqrt" in x.mnemonic else 0x53], x.mnemonic.endswith("ss"), names[x.reg_name(d.reg)], mem, None if mem else names[x.reg_name(s.reg)])
        u.mem_write(a, b"\xcc" + b"\x90" * (x.size - 1))

    def go(uc, no, data):
        a = uc.reg_read(UC_X86_REG_RIP); a = a if a in at else a - 1
        fn, scalar, dst, mem, src = at[a]
        if mem: v = bytes(uc.mem_read((uc.reg_read(mem[0]) if mem[0] else 0) + (uc.reg_read(mem[1]) * mem[2] if mem[1] else 0) + mem[3], 4 if scalar else 16)).ljust(16, b"\0")
        else: v = uc.reg_read(XMM[src]).to_bytes(16, "little")
        ctypes.memmove(E._src, v, 16); fn(ctypes.addressof(E._src), ctypes.addressof(E._dst)); r = bytes(E._dst)
        if scalar: r = r[:4] + uc.reg_read(XMM[dst]).to_bytes(16, "little")[4:]
        uc.reg_write(XMM[dst], int.from_bytes(r, "little"))
    u.hook_add(UC_HOOK_INTR, go); E._keep.append(go)


if not hasattr(u, "_estimates"): u._estimates = True; native_estimates()  # once: op2_cases.py imports this file beside __main__, and a second hook would take rcpps(rcpps(x))
T0 = A._t0 if hasattr(A, "_t0") else H._t0


def libm(slot, name, n=1):
    fn = getattr(T0, name); fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float] * n
    hook_import(slot, lambda uc: set_xmm_f(0, fn(*[xmm_f(i) for i in range(n)])))


for slot, name in ((0x180467268, "V_tanf"), (0x180467278, "V_expf"), (0x180467280, "V_logf"), (0x180467320, "V_atanf"), (0x180467480, "V_exp2f"), (0x180467488, "V_log2f"),
                   (0x1804674d0, "V_log10f"), (0x180467660, "V_acosf"), (0x1804677c8, "V_cosf"), (0x1804677d8, "V_sinf")): libm(slot, name)
libm(0x1804674e0, "V_atan2f", 2); libm(0x180467370, "V_remainderf", 2)
# ---- what an operator kills: {pointer, ..., count +0x18}
killed = []


def on_kill(uc, a, *_):
    if a == 0x1800372f0: l = uc.reg_read(UC_X86_REG_RCX); p, n = struct.unpack("<Q", uc.mem_read(l, 8))[0], struct.unpack("<i", uc.mem_read(l + 0x18, 4))[0]
    else: p, n = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8) & 0xffffffff
    if n: killed.extend(struct.unpack("<%di" % n, uc.mem_read(p, 4 * n)))


for a in (0x1800372f0, 0x18004cf20): u.mem_write(a, b"\xc3"); u.hook_add(UC_HOOK_CODE, on_kill, begin=a, end=a)
# ---- which attributes it reads and writes (two banks: the current values, then the initial ones)
seen = [set(), set(), set()]
u.hook_add(UC_HOOK_MEM_READ, lambda uc, t, a, s, v, d: seen[(a - AREA) // STEP // 49].add((a - AREA) // STEP % 49), begin=AREA, end=AREA + 98 * STEP - 1)
u.hook_add(UC_HOOK_MEM_WRITE, lambda uc, t, a, s, v, d: seen[2].add((a - AREA) // STEP), begin=AREA, end=AREA + 98 * STEP - 1)


cp_read = [False]
u.hook_add(UC_HOOK_MEM_READ, lambda *a: cp_read.__setitem__(0, True), begin=Collection.CPS, end=Collection.CPS + 0xe0 * 64 - 1)

# ---- fields by name
def fields_of(cls):
    out, todo = {}, [(cls, 0)]
    while todo:
        c, at = todo.pop(); c = CLASSES[c]
        for f in c["fields"]: out[f["name"]] = (f["type"], at + f["offset"])
        todo += [(b["name"], at + b["offset"]) for b in c["bases"]]
    return out


def write(ty, at, v):
    if ty in ENUMS or (ty.endswith("_t") and not isinstance(v, dict)) or ty == "int32": i32(at, ENUMS[ty][v] if isinstance(v, str) else int(v))
    elif ty == "bool": byte(at, 1 if v else 0)
    elif ty == "float32": put(at, [v])
    elif ty in ("Vector", "QAngle"): put(at, v)
    elif ty == "Color": u.mem_write(at, bytes(v if len(v) == 4 else list(v) + [255]))
    elif ty.startswith("char"): u.mem_write(at, v.encode() + b"\0")
    elif isinstance(v, dict):
        base = "CParticleVecInput" if ty.endswith("VecInput") else "CParticleFloatInput" if ty.endswith("FloatInput") else ty
        if ty.endswith("Input"): i32(at + 0x88 if base == "CParticleFloatInput" else at, 0x40 if base == "CParticleFloatInput" else 0)
        names = fields_of(base)
        for k, x in {**WEB["input_defaults"].get(ty, WEB["input_defaults"].get(base, {})), **v}.items():
            if k in names: write(*[names[k][0], at + names[k][1]], x)


def set_fields(cls, at, given):
    names, d = fields_of(cls), dict(WEB["classes"][cls]["defaults"])
    for k, v in {**d, **given}.items():
        if k not in names or isinstance(v, (str, list)) and names[k][0] in ("CUtlString",): continue
        if k in d and isinstance(d[k], dict) and isinstance(v, dict): v = {**d[k], **v}
        try: write(names[k][0], at + names[k][1], v)
        except Exception as e:
            if k in given: raise RuntimeError(f"{cls}.{k} {names[k]} {v!r}: {e!r}")


# ---- random inputs, as the document holds them
def fin(kinds=(0, 0, 2, 2, 4, 21, 23), lo=-5, hi=5):
    """A float input: literal, random (constant or varying), collection age, an attribute, a vector's component."""
    t = R.choice(kinds)
    k = {"m_nType": t, "m_nMapType": 0}
    if t == 0: k["m_flLiteralValue"] = F(R.uniform(lo, hi))
    if t == 2: k.update(m_flRandomMin=F(R.uniform(lo, hi)), m_flRandomMax=F(R.uniform(lo, hi)), m_nRandomMode=R.randint(0, 1), m_bHasRandomSignFlip=R.random() < 0.3)
    if t == 21: k["m_nScalarAttribute"] = R.choice([3, 7, 16])
    if t == 23: k.update(m_nVectorAttribute=R.choice([0, 2, 21]), m_nVectorComponent=R.randint(0, 2))
    return k


once = lambda lo=-5, hi=5: fin((0, 0, 0, 2, 4), lo, hi)
lit = lambda v: {"m_nType": 0, "m_nMapType": 0, "m_flLiteralValue": F(v)}
VLIT = lambda v: {"m_nType": 0, "m_vLiteralValue": v}


def vin(s=9, kinds=(0, 3, 7, 11, 12, 15, 16), each=fin):
    """A vector input: literal, attribute, control point value, float parts, interpolated, random."""
    t = R.choice(kinds); k = {"m_nType": t}
    if t == 0: k["m_vLiteralValue"] = r3(s)
    if t == 3: k.update(m_nVectorAttribute=R.choice([0, 21]), m_vVectorAttributeScale=r3(2))
    if t == 7: k.update(m_nControlPoint=R.randint(0, 3), m_vCPValueScale=r3(2))
    if t == 11: k.update(m_FloatComponentX=each(), m_FloatComponentY=each(), m_FloatComponentZ=each())
    if t in (12, 13): k.update(m_FloatInterp=each(), m_flInterpInput0=F(R.uniform(-3, 0)), m_flInterpInput1=F(R.uniform(0.5, 4)), m_vInterpOutput0=r3(s), m_vInterpOutput1=r3(s))
    if t in (15, 16): k.update(m_vRandomMin=r3(s), m_vRandomMax=r3(s))
    return k


vonce = lambda s=9: vin(s, (0, 0, 7, 11, 12), once)
tin = lambda types=(2, 2, 2, 0): {"m_nType": R.choice(types), "m_bUseOrientation": R.random() < 0.8, "m_nControlPoint": R.randint(0, 3)}


# ---- the collection
def value(a):
    if a in INT: return R.randint(0, 4095)
    if a in (0, 2): return r3(100)
    if a in (6, 22): return [unit() for _ in range(3)]
    if a in VEC: return [0.0] * 3 if R.random() < 0.05 else r3(2)
    if a == 1: return R.choice([0.0, F(R.uniform(0, 1)), F(R.uniform(0, 8)), F(R.uniform(0, 8)), F(R.uniform(0, 8)), F(R.uniform(0, 8))])
    if a in (7, 16): return R.choice([0.0, 1.0, unit(), unit(), unit()])
    if a in (4, 5, 12, 20): return F(R.uniform(-9, 9))
    if a == 34: return R.choice([1.0, 1.0, 0.0, unit()])
    return F(R.uniform(0, 9))


def bank(c, i, vals):
    at = AREA + STEP * (i * 49); ptr, stride = (0x2d8, 0x460) if i == 0 else (0x4c8, 0x650)
    for a, v in vals.items():
        c.next = at + a * STEP; c.attr(47, 3 if a in VEC else 1, v if a not in INT else [0.0] * len(v))
        if a in INT: i32(at + a * STEP, *v)
    for a in range(49): u64(c.BASE + ptr + 8 * a, at + a * STEP); byte(c.BASE + stride + a, 12 if a in VEC else 4)


def collection():
    u.mem_write(AREA, bytes(98 * STEP)); c, _, w = world(); B, n, t = c.BASE, w["first"] + w["n"], w["time"]
    cur = {a: w["cur"][a] if a in (8, 11) else [value(a) for _ in range(n)] for a in range(49)}
    if R.random() < 0.5: cur[2] = [[F(x + R.uniform(-9, 9)) for x in p] for p in cur[0]]
    init = {a: [value(a) for _ in range(n)] for a in range(49)}
    bank(c, 1, init); bank(c, 0, cur)
    w["c918"] = R.choice([0, 0x11, 0x55]); i32(B + 0x918, w["c918"])
    i32(B + 0x74, n, (n + 3) // 4); i32(B + 0x164, 64); u64(B + 0x28, 0); put(B + 0x40, [t] * 5); w["prevTime"] = R.choice([F(t - w["dt"])] * 3 + [F(1e23)]); put(B + 0x54, [w["prevTime"]])
    u.mem_write(c.CPS + 0xe0 * 4, bytes(0xe0 * 60))
    for i in range(64):
        e = c.CPS + 0xe0 * i; byte(e + 0x90, 1); put(e + 0x94, [-1.0])
        if i > 3: put(e + 0x18, [1, 0, 0]); put(e + 0x24, [0, 0, 1]); put(e + 0x30, [0, 1, 0])
        if i < 4: w["cps"][i].append(r3(200)); put(e + 0xc, w["cps"][i][7])
    u64(B + 0x20, 0); u64(B + 0xb0, SEED); i32(DEF + 0x70, 0); i32(DEF + 0x88, 0); i32(B + 0x910, w["counter"], w["sysSeed"]); u64(B + 0x1d8, Q)
    w.update(cur=cur, init=init, n=n, first=0)
    return c, w


def ready(cls, at, given, B):
    """An object of the class with its fields set, loaded and with a context."""
    names = fields_of(cls); u.mem_write(at, bytes(max(0x100, CLASSES[cls]["size"]))); u64(at, vtable(cls)); byte(at + 0x1b8, 1)
    if cls == "C_OP_SetFloat": put(at + 0x500, [1.0])  # its constructor (0x180261d41)
    set_fields(cls, at, given); slots = struct.unpack("<40Q", u.mem_read(vtable(cls), 320))
    if slots[6] != 0x180018100: call(slots[6], at, DEF)
    if slots[11] != 0x180018100: call(slots[11], at, B, SEED)
    return slots


_vt = {}
def vtable(cls):
    if cls not in _vt: _vt[cls] = vtable_of(cls)
    return _vt[cls]


def read_bank(a, n):
    rows, at = 3 if a in VEC else 1, AREA + a * STEP
    raw = get(at, ((n + 3) // 4) * 4 * rows)
    return [[raw[(p // 4) * 4 * rows + k * 4 + p % 4] for k in range(rows)] for p in range(n)]


def cp_bank(b):
    """Position and axes (forward, left, up) of a collection's 64 points."""
    at = struct.unpack("<Q", u.mem_read(b + 0x170, 8))[0]; out = []
    for i in range(64):
        x = struct.unpack("<15I", u.mem_read(at + 0xe0 * i, 60)); out.append([*x[0:3], *x[6:9], *x[12:15], *x[9:12]])
    return out


# ---- the query's TraceLine (vf 0x20): it answers the case's fraction (+0xac)
traced, tracing = u._trace = getattr(u, "_trace", ([], [1.0]))  # one pair: this file is imported twice
def answer_trace(uc):
    st = struct.unpack("<9Q", uc.mem_read(uc.reg_read(UC_X86_REG_RSP), 72)); get3 = lambda r: struct.unpack("<3I", uc.mem_read(uc.reg_read(r), 12))
    traced.extend([*get3(UC_X86_REG_RDX), *get3(UC_X86_REG_R8)]); put(st[8] + 0xac, [tracing[0]])
hook_import(Q + 0x10 + 0x20, answer_trace)
hook_import(Q + 0x10 + 0x40, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0))  # the collision group by name
u.mem_write(0x18037eb60, b"\xc3")  # the empty answer it is handed
for a in (0x180008e30, 0x180008e40, 0x180008e90): call(a)  # the axes 0x1805e4430 / 0x1805e4450 / 0x1805e4480


KIDS = HEAP + 0xb0_0000
def child(B, i, n, x, time):
    """The i-th child collection of B: its definition's group, and one place for all its points."""
    b = KIDS + i * 0x6000; u64(B + 0x20 if not i else b - 0x6000 + 0x30, b); O.points(b); d = b + 0x5000; u.mem_write(d, bytes(0x400))
    u64(b + 0x18, d); u64(d, d + 0x10); i32(d + 0x270, x["group"]); put(b + 0x50, [x.get("time", time)]); u64(b + 0x30, 0)
    i32(b + 0x91c, x.get("live", 0)); i32(b + 0x8bc, x.get("bits", 0)); byte(b + 0x8c1, x.get("stop", 0))
    for p in range(64): i32(b + 0x1090 + 0xe0 * p, 1); put(b + 0x1000 + 0xe0 * p, x["at"]); put(b + 0x1000 + 0xe0 * p + 0x18, [1, 0, 0, 0, 0, 1, 0, 1, 0])
    return b


def one(name, spec):
    c, w = collection(); B, n = c.BASE, w["n"]; s = R.choice([1.0, 1.0, unit()]); H.heap[0] = HEAP + 0x60_0000; seed_thread()
    k = spec(c, w); given = k.pop("f"); cls = "C_OP_" + name; force = CLASSES[cls]["bases"][0]["name"] == "CParticleFunctionForce"
    s = k.pop("strength", s); slots = ready(cls, OBJ, given, B); killed.clear()
    if "before" in k: k.pop("before")()
    bases = [B] + [A.PARENT, O.GRAND][:k.get("depth", 0)]
    for a, b in zip(bases[1:], bases): O.points(a); u64(b + 0x28, a); put(a + 0x50, [w["time"]])
    for a in bases[1:]:
        for i in range(64): put(a + 0x1000 + 0xe0 * i + 0x18, [1, 0, 0, 0, 0, 1, 0, 1, 0])
    for i, x in enumerate(k.get("kids", [])): bases.append(child(B, i, len(k["kids"]), x, w["time"]))
    if "again" in k: call(slots[11 if k["again"] == "init" else 21], OBJ, B, SEED)  # context_cases.py: over what "before" left
    old = [cp_bank(a) for a in bases]; traced.clear(); tracing[0] = k.get("frac", 1.0)
    for x in seen: x.clear()
    cp_read[0] = False
    if force:
        blocks = (n + 3) // 4; acc = [r3(50) for _ in range(n)]; u.mem_write(ACC, bytes(0x1000)); mass = SCR + 0xb00; put(mass + 0x10, [1.0] * 4); u64(mass, mass + 0x10); i32(mass + 8, 1)
        put(ACC, sum(([(acc[b * 4 + l][r] if b * 4 + l < n else 0.0) for l in range(4)] for b in range(blocks) for r in range(3)), []))
        call(slots[34], OBJ, ACC, B, mass, (blocks, U32(s), SEED)); k["acc"], k["resAcc"] = acc, c.read_attr(ACC, 3, n)
    else: set_xmm_f(2, s); call(slots[34], OBJ, B, 0, SEED)
    ptr = lambda a: (struct.unpack("<Q", u.mem_read(B + 0x2d8 + 8 * a, 8))[0] - AREA) // STEP
    reads, inits, wrote = set(seen[0]), set(seen[1]), {a % 49 for a in seen[2]}
    outs = sorted(wrote | {a for a in (0, 2) if ptr(a) != a})
    k.update({q: w[q] for q in ("time", "dt", "prevDt", "prevTime", "sysSeed", "counter", "earlier", "c918", "cps", "n", "first")}, cls=name, f=given, strength=s, outs=outs,
             res=[read_bank(ptr(a), n) for a in outs], killed=sorted(killed), drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"])
    now = [cp_bank(a) for a in bases]; k["points"] = [dict(b=b, i=i, p=now[b][i]) for b in range(len(bases)) for i in range(64) if now[b][i] != old[b][i]]
    if k["points"]: cp_read[0] = True
    if "frac" in k: k["trace"] = list(traced)
    k["cur"] = {a: w["cur"][a] for a in sorted(reads | wrote | {1, 11})}; k["init"] = {a: w["init"][a] for a in sorted(inits)}
    if not cp_read[0]: k["cps"] = []
    if "after" in k: k.update(k.pop("after")())
    return k


if __name__ == "__main__":
    a = sys.argv; SPECS = __import__(a[5] if len(a) > 5 else "op2_cases").SPECS; H.R.seed(int(a[3]) if len(a) > 3 else 20261227); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 11):
        for name in (a[4].split(",") if len(a) > 4 and a[4] else SPECS):
            try: out.append(one(name, SPECS[name]))
            except Exception as e: s = f"{name} {e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", err or "")

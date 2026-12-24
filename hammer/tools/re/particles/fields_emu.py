"""The harness for the initializers read 2026-12-23 (PARTICLE_SIM.md 11.10): each class' own vf 0x30 (post-load), 0x58
(context init) and 0x120 (0x1800a0e60) run in unicorn on init_emu.py's fake collection. A case carries the class' fields
under their schema names, so initializers-fields.test.ts needs nothing per class.

    python fields_<group>_emu.py <out.json> [rounds] [seed] [class,class..]   (HAMMER_BINARIES as for attr_emu.py)

A group registers its classes with @case("PositionWarp", ...): the function fills OBJ and returns (fields, attributes to
compare[, extras of the case]); `keep` lists the attributes the port reads besides the usual ones.
"""
from attr_emu import *
import attr_emu as A

CASES, NATIVE = {}, set()
INTS = (11, 14, 33, 44, 45, 46, 47)
VECS = (0, 2, 6, 15, 17, 21, 22, 30, 32, 41, 42, 43, 48)
uni = lambda lo, hi: F(R.uniform(lo, hi))


def case(cls, *fns, keep=(), runs=(1,)):
    def reg(f):
        CASES[cls] = (vtable_of("C_INIT_" + cls), f, keep, runs)
        for a in fns: native_in(a)
        return f
    return reg


def native_in(start):
    """rsqrtps / rcpps / rsqrtss / rcpss of the function at `start` on the processor itself (registers only)."""
    import capstone, bisect
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    P.parse_data_directories([3])
    end = next((PB + e.struct.EndAddress for e in P.DIRECTORY_ENTRY_EXCEPTION if PB + e.struct.BeginAddress == start), None)
    if end is None: raise RuntimeError("no function at %x" % start)
    parts = {PB + e.struct.BeginAddress: PB + e.struct.EndAddress for e in P.DIRECTORY_ENTRY_EXCEPTION}
    while end in parts: end = parts[end]  # the function's later parts have entries of their own
    for x in md.disasm(bytes(u.mem_read(start, end - start)), start):
        if x.mnemonic not in ("rsqrtps", "rcpps", "rsqrtss", "rcpss") or x.address in NATIVE: continue
        NATIVE.add(x.address)
        dst, src = [int(t.strip()[3:]) for t in x.op_str.split(",")]
        code = bytes([0x0F, 0x10, 0x01, 0x0F, 0x52 if x.mnemonic[1] == "s" else 0x53, 0xC0, 0x0F, 0x11, 0x02, 0xC3])
        at = H._stubs2 + 16 * len(NATIVE); ctypes.memmove(at, code, len(code)); fn = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(at)

        def hook(uc, a, size, data, fn=fn, src=src, dst=dst, single=x.mnemonic[-2:] == "ss"):
            s, d = (ctypes.c_uint8 * 16)(*uc.reg_read(XMM[src]).to_bytes(16, "little")), (ctypes.c_uint8 * 16)()
            fn(ctypes.addressof(s), ctypes.addressof(d)); r = bytes(d)
            if single: r = r[:4] + uc.reg_read(XMM[dst]).to_bytes(16, "little")[4:]
            uc.reg_write(XMM[dst], int.from_bytes(r, "little")); uc.reg_write(UC_X86_REG_RIP, a + size)
        u.hook_add(UC_HOOK_CODE, hook, begin=x.address, end=x.address); A._keep2.append(hook)


A._keep2 = []
H._stubs2 = k32.VirtualAlloc(None, 8192, 0x3000, 0x40)
ms = [0]
hook_import(0x1804674f0, lambda uc: uc.reg_write(UC_X86_REG_RAX, ms[0]))  # Plat_MSTime

# field writers: each puts the value into OBJ and answers what the schema field holds
fl = lambda o, v: (put(OBJ + o, [v]), v)[1]
flag = lambda o, p=0.5: (lambda v: (byte(OBJ + o, v), v)[1])(R.random() < p)
whole = lambda o, v: (i32(OBJ + o, v), v)[1]
triple = lambda o, v: (put(OBJ + o, v), v)[1]
fin = lambda o: floats(OBJ + o)
vin = lambda o, *a, **k: vec(OBJ + o, *a, **k)
xf = lambda o, *a: xform(OBJ + o, *a)


def fix(o, v):
    """A float input with a literal."""
    f = floats(OBJ + o); f.update(type=0, literal=v); i32(OBJ + o + 0x10, 0); put(OBJ + o + 0x18, [v])
    return f


def trace(uc):
    """The query's TraceLine (vf 0x20): a hit fraction, where it is, its normal and the start in a solid (+0xbb) worked out
    from both ends, as the test does it."""
    s, e = (struct.unpack("<3f", uc.mem_read(uc.reg_read(r), 12)) for r in (UC_X86_REG_RDX, UC_X86_REG_R8))
    sp = uc.reg_read(UC_X86_REG_RSP); out = struct.unpack("<Q", uc.mem_read(sp + 0x40, 8))[0]
    traces.append([list(map(U32, s)), list(map(U32, e)), struct.unpack("<Q", uc.mem_read(sp + 0x28, 8))[0], uc.mem_read(sp + 0x38, 1)[0]])
    x = U32(s[0]) ^ U32(e[1]) ^ U32(e[2]); k = x & 7; frac = 1.0 if k > 4 else k / 8
    put(out + 0x84, [b if frac == 1.0 else F(F(F(b - a) * frac) + a) for a, b in zip(s, e)]); byte(out + 0xbb, x >> 3 & 7 == 0); byte(out + 0x50, (x >> 6 & 1) << 3 | x >> 7 & 7)
    put(out + 0xac, [frac]); put(out + 0x90, [[0.0, 0.0, 1.0], [0.6000000238418579, 0.0, 0.800000011920929]][k & 1])


def stub(at, fn=lambda uc: None):
    """The function at `at` does `fn` and returns."""
    def hook(uc, a, size, data):
        fn(uc); sp = uc.reg_read(UC_X86_REG_RSP); uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
    u.hook_add(UC_HOOK_CODE, hook, begin=at, end=at); A._keep2.append(hook)


traces = []
stub(0x18037eb60)  # CGameTrace's constructor
hook_import(Q + 0x10 + 0x20, trace)
hook_import(Q + 0x10 + 0x40, lambda uc: uc.reg_write(UC_X86_REG_RAX, 5))  # the collision group's number


def one(cls):
    vt, make, keep, runs = CASES[cls]
    u.mem_write(Collection.ATTRS, bytes(0x8_0000))
    c, at, w = world(); i32(c.BASE + 0x78, (w["first"] + w["n"] + 3) // 4); B, cur, last = c.BASE, w["cur"], w["first"] + w["n"]
    for a in range(49):
        if a in at: continue
        if a in INTS: cur[a] = [R.randint(0, 9) for _ in range(last)]; at[a] = c.attr(a, 1, cur[a]); i32(at[a], *cur[a])
        else: cur[a] = some(last, (lambda: r3(9)) if a in VECS else (lambda: uni(0, 1)) if a in (1, 7, 16) else (lambda: uni(-5, 9))); at[a] = c.attr(a, 3 if a in VECS else 1, cur[a])
    u.mem_write(OBJ, bytes(0x4000)); u64(OBJ, vt); byte(OBJ + 0x1b8, 1); seed_thread(); H.heap[0] = HEAP + 0x60_0000
    w["values"] = R.choice([0, 0, 2, 5]); u64(B + 0x150, w["values"]); u64(B + 0x1d8, Q); traces.clear()
    w["opStart"] = R.choice([0.0, 0.0, uni(0, 3)]); put(B + 0x60, [w["opStart"]]); ms[0] = w["ms"] = R.choice([0, 1234, 0x8123_4567])
    r = make(c, at, w); fields, outs, extra = (*r, {})[:3]; mask = extra.pop("mask", (1 << 49) - 1); after = extra.pop("after", dict)
    k = dict(cls=cls, fields=fields, runs=R.choice(runs), **extra)
    slots = struct.unpack("<24Q", u.mem_read(vt, 192))
    if slots[6] != 0x180018100: call(slots[6], OBJ, DEF)
    if slots[11] != 0x180018100: call(slots[11], OBJ, B, SEED)
    for _ in range(k["runs"]):
        i32(B + 0x94, 0); call(0x1800a0e60, OBJ, B, w["first"], w["n"], (mask, SEED))
    k.update(w, mask=mask, outs=outs, drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"], traces=[t[:] for t in traces],
             res=[c.read_attr(at[a], 3 if a in VECS else 1, last)[0 if k.get("all") else w["first"]:] for a in outs])
    attrs = {v for v in _attrs(fields)} | {0, 2, 3, 8, 11, 21, *outs, *keep, *extra.get("reads", ())}
    k["cur"] = {a: v for a, v in cur.items() if a in attrs}; k.update(after())
    return k


def _attrs(f):
    """The attributes the fields' inputs name."""
    if isinstance(f, dict):
        for n, v in f.items():
            if n == "attr" and isinstance(v, int): yield v
            else: yield from _attrs(v)
    elif isinstance(f, list):
        for v in f: yield from _attrs(v)


def main():
    a = sys.argv; R.seed(int(a[3]) if len(a) > 3 else 20261223); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 12):
        for cls in (a[4].split(",") if len(a) > 4 else CASES):
            try: out.append(one(cls))
            except Exception as e: s = f"{cls} {e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", err or "")

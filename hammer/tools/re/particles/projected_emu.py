"""C_OP_RenderProjected's update (particles_20261124.dll 0x1802ea5e0) and the box the client makes of each description
(client_20261124.dll 0x180b1e660) in unicorn, on fields_emu.py's fake collection with a query that writes the
descriptions down, for web/src/features/particle-render/projected-draws.test.ts.

    python projected_emu.py <out.json> [rounds] [seed]   (HAMMER_BINARIES as for attr_emu.py)
"""
from fields_emu import *
import fields_b_emu  # V_atan2f, native
import attr_emu

UPDATE, CLIENT, BUILT = 0x1802ea5e0, 0x180b1e660, 0x180b1e899
X = HEAP + 0xa0_0000
SLOTS, FAKE, CTX, ROOT, PARENT, LIST2, TOK = X, X + 0x1000, X + 0x800, X + 0x3000, X + 0x4000, X + 0x5000, X + 0x5800
descs, common = [], []
native_in(UPDATE); native_in(0x18035d720)

# the client, in a machine of its own: up to where the 3x4 lies at rbp - 0x50
_c = pefile.PE(os.path.join(BIN, "client_20261124.dll"), fast_load=True); CB = _c.OPTIONAL_HEADER.ImageBase; _img = _c.get_memory_mapped_image()
v = Uc(UC_ARCH_X86, UC_MODE_64); v.mem_map(CB, (len(_img) + 0xfff) & ~0xfff, UC_PROT_ALL); v.mem_write(CB, _img); v.mem_map(STACK, 0x10_0000); v.mem_map(SCR, 0x1000)
_c.parse_data_directories([1])
SINCOS = next(i.address for d in _c.DIRECTORY_ENTRY_IMPORT for i in d.imports if i.name == b"V_sincosf")
v.mem_write(SCR, b"\xc3"); v.mem_write(SINCOS, struct.pack("<Q", SCR))


def _sincos(uc, a, size, data):
    s, c = ctypes.c_float(), ctypes.c_float(); x = struct.unpack("<f", uc.reg_read(XMM[0]).to_bytes(16, "little")[:4])[0]
    attr_emu._t0.V_sincosf(x, ctypes.addressof(s), ctypes.addressof(c))
    uc.mem_write(uc.reg_read(UC_X86_REG_RDX), bytes(s)); uc.mem_write(uc.reg_read(UC_X86_REG_R8), bytes(c))


v.hook_add(UC_HOOK_CODE, _sincos, begin=SCR, end=SCR)


def box(d):
    """The setters' members (0x180b7f300), then the build."""
    o, f = SCR + 0x100, lambda k, n=1: d[k:k + 4 * n]
    v.mem_write(o, bytes(0x90))
    for at, k, n in ((0x18, 0x18, 3), (0x24, 0x24, 3), (0x10, 0x30, 1), (0x14, 0x34, 1), (8, 0x38, 2)): v.mem_write(o + at, f(k, n))
    sp = STACK + 0xf_0000; v.reg_write(UC_X86_REG_RSP, sp - 8); v.reg_write(UC_X86_REG_RCX, o)
    v.emu_start(CLIENT, BUILT)
    return list(struct.unpack("<12I", v.mem_read(v.reg_read(UC_X86_REG_RBP) - 0x50, 48)))


def told(uc):
    d = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 0x98)); out = uc.reg_read(UC_X86_REG_R8)
    I = lambda k, n=1: list(struct.unpack_from("<%dI" % n, d, k)); q = lambda k: struct.unpack_from("<Q", d, k)[0]
    rd = lambda at, n: list(struct.unpack("<%dI" % n, uc.mem_read(at, 4 * n))) if n else []
    descs.append(dict(p=out - 8, material=(q(0x10) - 0x5000_0000_0000) if q(0x10) else -1, tint=I(0x40, 4),
                      flags=d[0x60] & 15, matrix=box(d), scalars=rd(q(0x70), 2 * I(0x68)[0]), vectors=rd(q(0x88), 4 * I(0x80)[0])))


hook_import(Q + 0x10 + 0xf0, told)
SYS = X + 0x6000; u64(SYS, SYS + 0x10); u64(0x180655bf0, SYS)
for off in (0x468, 0x3e8): hook_import(SYS + 0x10 + off, lambda uc: uc.reg_write(UC_X86_REG_RAX, 7))
stub(0x1800128e0, lambda uc: common.append(get(uc.reg_read(UC_X86_REG_R8), 4)))
DEL = X + 0x6800; hook_import(DEL + 8, lambda uc: gone.append((uc.reg_read(UC_X86_REG_RCX) - FAKE) // 0x20))
gone = []


def one():
    u.mem_write(Collection.ATTRS, bytes(0x8_0000)); u.mem_write(X, bytes(0x6000))
    c, at, w = world(); last, B, cur = w["first"] + w["n"], c.BASE, w["cur"]
    for a in range(49):
        if a in at: continue
        if a in INTS: cur[a] = [R.randint(0, 9) for _ in range(last)]; at[a] = c.attr(a, 1, cur[a]); i32(at[a], *cur[a])
        else: cur[a] = some(last, (lambda: r3(1)) if a in VECS else (lambda: uni(0, 1)) if a in (1, 7, 16) else (lambda: uni(-5, 9))); at[a] = c.attr(a, 3 if a in VECS else 1, cur[a])
    for p in range(last):
        n = R.choice([[0.0, 0.0, 1.0], [0.0, 1.0, 0.0], [0.0, -1.0, 0.0], [0.0] * 3, r3(1), r3(1), r3(1)]); m = math.sqrt(sum(x * x for x in n))
        cur[21][p] = [F(x / m) if m else 0.0 for x in n]
        cur[6][p] = [uni(0, 1) for _ in range(3)]; cur[3][p] = R.choice([0.0, uni(0, 5), uni(0, 50)]); cur[4][p] = uni(-7, 7)
    for a in (21, 6): at[a] = c.attr(a, 3, cur[a])
    for a in (3, 4): at[a] = c.attr(a, 1, cur[a])
    u.mem_write(OBJ, bytes(0x1000)); u64(OBJ, vtable_of("C_OP_RenderProjected")); byte(OBJ + 0x1b8, 1); seed_thread(); H.heap[0] = HEAP + 0x60_0000
    u64(B + 0x150, 0); w["values"] = 0; u64(B + 0x1d8, Q); put(B + 0x40, [w["time"]] * 4)
    i32(B + 0x74, last); byte(B + 0x8bc, 0); byte(B + 0x8c0, 0x80); u64(B + 0x28, 0); u64(B + 0x1e0, PARENT); u64(PARENT + 0xb8, 1); u64(PARENT + 0xa8, 1); u64(B + 0x3c0, SLOTS); u64(0x18065b3a8, 0)
    for p in range(last):
        o = FAKE + 0x20 * p; u64(o, DEL); u64(o + 16, B); i32(o + 24, 1, 7); u64(SLOTS + 8 * p, o)
    n = R.choice([1, 2, 4]); mats = [R.choice([0, 1, 1, 1]) and i + 1 for i in range(n)]
    i32(OBJ + 0x240, n); u64(OBJ + 0x248, LIST2)
    for i, m in enumerate(mats): u64(LIST2 + 8 * i, 0x5000_0000_0000 + i if m else 0)
    f = dict(m_bProjectCharacter=flag(0x230), m_bProjectWorld=flag(0x231), m_bProjectWater=flag(0x232), m_bFlipHorizontal=flag(0x233), m_bEnableProjectedDepthControls=flag(0x234),
             m_flMinProjectionDepth=fl(0x238, uni(-128, 0)), m_flMaxProjectionDepth=fl(0x23c, uni(0, 128)), m_flMaterialSelection=fin(0x258), m_flAnimationTimeScale=fl(0x3d0, uni(0, 2)), m_bOrientToNormal=flag(0x3d4),
             m_flRadiusScale=fin(0x3f0), m_flAlphaScale=fin(0x568), m_flRollScale=fin(0x6e0), m_nAlpha2Field=whole(0x858, R.choice([16, 7])), m_vecColorScale=vin(0x860), m_nColorBlendType=whole(0xf38, R.randint(0, 12)))
    vs = [(R.choice([7, 3, 16]), uni(-2, 2)), (R.choice([6, 21, 0]), uni(-2, 2))]; L = LIST2 + 0x100
    i32(OBJ + 0x3d8, 2); u64(OBJ + 0x3e0, L); u64(OBJ + 0xf48, TOK); i32(TOK, 11, 22)
    for i, (a, k) in enumerate(vs): i32(L + 16 * i + 8, a); put(L + 16 * i + 12, [k])
    descs.clear(); common.clear(); gone.clear(); put(CTX, [1.0, 1.0, 1.0, 1.0, 0.0])
    for o in (0x258, 0x3f0, 0x568, 0x6e0, *(0x860 + s for s in (0xa8, 0x220, 0x398, 0x510))): i32(OBJ + o + 0x88, 0xc0)  # the seeds lie in the context
    i32(CTX + 0xc0, *[1234] * 0xd0)
    counter = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0]
    call(UPDATE, OBJ, B, CTX)
    for d in descs: d["p"] = (d["p"] - FAKE) // 0x20
    w["cur"] = {a: x for a, x in cur.items() if a in set(_uses(f)) | {0, 1, 2, 3, 4, 6, 7, 8, 11, 16, 21, *[a for a, _ in vs]}}
    return dict(fields=f, **w, mats=mats, vars=vs, decals=[dict(d) for d in descs], gone=gone[:], drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - counter)


def _uses(f):
    if isinstance(f, dict):
        for n, x in f.items():
            if n == "attr" and isinstance(x, int): yield x
            else: yield from _uses(x)
    elif isinstance(f, list):
        for x in f: yield from _uses(x)


if __name__ == "__main__":
    a = sys.argv; R.seed(int(a[3]) if len(a) > 3 else 20261223); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 14):
        try: out.append(one())
        except Exception as e: s = f"{e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", sum(len(c["decals"]) for c in out), "decals", err or "")

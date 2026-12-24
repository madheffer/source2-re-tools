"""C_OP_RenderGpuImplicit out of particles_20261124.dll in unicorn, for web/src/features/particle-render/implicit-columns.test.ts:
the whole draw 0x1802ddb70 (inputs, the farthest-first order 0x1800238b0, the per-particle radii) with the surface
manager's 0x1800151b0 / 0x180012cf0 behind it, up to the two buffers it uploads (vf 0x380) and the constants it sets.

    python implicit_emu.py <out.json> [rounds] [seed]    the draw's cases; the committed vectors are the small ones of a run
    python implicit_emu.py --tables <out.ts>             0x180010d80's lookup buffer (web/src/data/implicit-tables.ts)

(HAMMER_BINARIES as for attr_emu.py; MAX_BYTES draws a case again whose bricks take more.) The camera bias' rsqrtps runs
natively on this machine (Windows only): unicorn's is exact, the CPU's an estimate. Replaced: the resource system, the render context, the allocator, the frustum (none)
and the buffers' growth 0x180012120, which runs apart (`grow`).
"""
import base64, ctypes
from fields_emu import *

DRAW, SETUP, GROW, STOP = 0x1802ddb70, 0x180010d80, 0x180012120, 0x1800122f0
X = HEAP + 0xa0_0000
CTX, LAYER, VIEW, LVT, MAT, MOBJ, RC, RCVT, MGR, DEV, CV, TINT, MEMP, MEMO = (X + 0x400 * i for i in range(14))
MGR = X + 0x5000; BIG = 0x9000_0000; u.mem_map(BIG, 0x800_0000)
q8 = lambda a: struct.unpack("<Q", u.mem_read(a, 8))[0]
rax = lambda v: (lambda uc: uc.reg_write(UC_X86_REG_RAX, v))
uploads, consts, made, top, sizes = [], {}, [], [BIG], {}


def take(size):
    at = top[0]; top[0] += (size + 0x3f) & ~0x1f; sizes[at] = size
    return at


def grown(uc):
    """g_pMemAlloc's Realloc"""
    old, size = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8); at = take(size)
    if old: uc.mem_write(at, bytes(uc.mem_read(old, min(size, sizes[old]))))
    uc.reg_write(UC_X86_REG_RAX, at)


def realloc(uc):
    """UtlVectorMemory_Alloc(old, .., size, used)"""
    old, size, used = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9)
    at = take(size)
    if old and used: uc.mem_write(at, bytes(uc.mem_read(old, used)))
    uc.reg_write(UC_X86_REG_RAX, at)


hook_import(0x180467930, realloc)
hook_import(0x180467920, lambda uc: uc.reg_write(UC_X86_REG_RAX, max(2 * (uc.reg_read(UC_X86_REG_RCX) & 0xffff_ffff), uc.reg_read(UC_X86_REG_R8) & 0xffff_ffff)))
hook_import(0x180467250, rax(0)); hook_import(0x180467988, rax(0))
u64(0x180467980, MEMP); u64(MEMP, MEMO); u64(MEMO, MEMO + 0x10)
hook_import(MEMO + 0x18, lambda uc: uc.reg_write(UC_X86_REG_RAX, take(uc.reg_read(UC_X86_REG_RDX)))); hook_import(MEMO + 0x28, lambda uc: None); hook_import(MEMO + 0x20, grown)
hook_import(MEMO + 0x98, lambda uc: uc.reg_write(UC_X86_REG_RAX, sizes[uc.reg_read(UC_X86_REG_RDX)]))  # GetSize: as asked for
# the resource system: vf 0x158 makes a buffer, vf 0x160 one of {count, stride} with its data, which is kept
u64(0x180655ba0, DEV); u64(DEV, DEV + 0x10)


def buffer(uc):
    d, sp = uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_RSP)
    count, stride = struct.unpack("<QI", uc.mem_read(d, 12)); data = struct.unpack("<Q", uc.mem_read(sp + 0x30, 8))[0]
    made.append(bytes(uc.mem_read(data, count * stride)) if data else b"")
    uc.reg_write(UC_X86_REG_RAX, 0x100 + len(made))


hook_import(DEV + 0x10 + 0x158, rax(0x99)); hook_import(DEV + 0x10 + 0x160, buffer)
u64(RC, RCVT)
hook_import(RCVT + 0x380, lambda uc: uploads.append(bytes(uc.mem_read(uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9)))) if len(uploads) < 2 else None)
# the layer (tint, frustum), the material and its mode for the layer
u64(LAYER, LVT); hook_import(LVT + 0x1d8, lambda uc: None); hook_import(LVT + 0x198, rax(0))
u64(MAT, MOBJ); i32(MAT + 0x20, 1); u64(MOBJ, MOBJ + 0x10); hook_import(MOBJ + 0x10 + 0x28, rax(0x77))
u64(CTX, RC); u64(CTX + 8, LAYER); u64(CTX + 0x10, VIEW); put(CTX + 0x5c, [1.0]); u64(CTX + 0x60, TINT); put(TINT, [1.0, 1.0, 0.0])
for g in (0x18065bc68, 0x18065bc88, 0x18065bc28, 0x18065bc58, 0x18065bd98): u64(g, CV)
u64(0x18065b3b8, MGR)

RUN = [True]
_k = ctypes.windll.kernel32; _k.VirtualAlloc.restype = ctypes.c_void_p
_k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
_stub = _k.VirtualAlloc(None, 4096, 0x3000, 0x40)
ctypes.memmove(_stub, bytes([0x0F, 0x10, 0x01, 0x0F, 0x52, 0xC0, 0x0F, 0x11, 0x02, 0xC3]), 10)  # movups xmm0,[rcx]; rsqrtps xmm0,xmm0; movups [rdx],xmm0; ret
_rsq = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(_stub)


def native_rsqrtps(uc, at, size, data):
    a, b = (ctypes.c_uint8 * 16)(), (ctypes.c_uint8 * 16)()
    ctypes.memmove(a, uc.reg_read(UC_X86_REG_XMM2).to_bytes(16, "little"), 16); _rsq(ctypes.addressof(a), ctypes.addressof(b))
    uc.reg_write(UC_X86_REG_XMM1, int.from_bytes(bytes(b), "little")); uc.reg_write(UC_X86_REG_RIP, at + size)


assert bytes(u.mem_read(0x180025207, 3)) == b"\x0f\x52\xca"  # rsqrtps xmm1, xmm2
u.hook_add(UC_HOOK_CODE, native_rsqrtps, begin=0x180025207, end=0x180025207)


def hooked(at, fn):
    """The function at `at` replaced by `fn` while the draw runs."""
    def h(uc, a, size, data):
        if not RUN[0]: return
        fn(uc); sp = uc.reg_read(UC_X86_REG_RSP); uc.reg_write(UC_X86_REG_RSP, sp + 8); uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
    u.hook_add(UC_HOOK_CODE, h, begin=at, end=at); A._keep2.append(h)


tok = lambda uc: uc.reg_read(UC_X86_REG_RDX) & 0xffff_ffff
hooked(GROW, lambda uc: consts.__setitem__("kb", get(uc.reg_read(UC_X86_REG_RDX) + 0x60, 2)))
hooked(0x1800124a0, lambda uc: None); hooked(0x180012bf0, lambda uc: None)
hooked(0x1800126c0, lambda uc: consts.__setitem__(tok(uc), uc.reg_read(UC_X86_REG_R8) & 0xffff_ffff))
VEC = [lambda uc: consts.__setitem__(tok(uc), get(uc.reg_read(UC_X86_REG_R8), 3))]  # a vector constant is set
hooked(0x1800128e0, lambda uc: VEC[0](uc))
END, LIMIT = [False], [int(os.environ.get('MAX_BYTES', 1 << 30))]  # cases with more bricks than this are drawn again


STOPS = [True]


def stop(uc, a, size, data):
    if RUN[0] and STOPS[0]: END[0] = True; uc.emu_stop()


u.hook_add(UC_HOOK_CODE, stop, begin=STOP, end=STOP)
for single in (0x1800151b0, 0x180012cf0):
    u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: consts.__setitem__("single", int(a == 0x180012cf0)) or consts.__setitem__("threshold", U32(xmm_f(8))) or consts.__setitem__("radius", U32(xmm_f(7))), begin=single, end=single)

VERTS, INDICES, BRICK, ORIGIN, SIZE, STEP = 0x17e436a0, 0x5e614a7f, 0xe2a8831a, 0x77db36e5, 0x2ae3c86d, 0x3a19d3c0


def one(i):
    u.mem_write(Collection.ATTRS, bytes(0x8_0000)); u.mem_write(LAYER + 0x10, bytes(12)); u.mem_write(OBJ, bytes(0x1000)); u.mem_write(MGR, bytes(0x500)); u.mem_write(TINT + 12, b"\0")
    c, at, w = world(); B, cur = c.BASE, w["cur"]
    last = R.choice([1, 2, 3, 5, 9, 17, 33, 34, 60, 90]) if i % 6 else R.choice([150, 400]); spread = R.choice([2, 10, 40, 40, 150]) if i % 6 else 600
    w.update(first=0, n=last)
    cur[0] = [[uni(-spread, spread), uni(-spread, spread), uni(-spread / 3, spread / 3)] for _ in range(last)]
    for p in range(last):
        if R.random() < 0.1: cur[0][p] = list(R.choice(cur[0]))  # equal keys
    same = R.random() < 0.2; one_r = uni(1, 9)
    cur[3] = [one_r if same else R.choice([uni(1, 9), uni(4, 14), uni(-6, 6), 0.0]) for _ in range(last)]
    for a in (8, 11, 2, 21): cur[a] = (cur[a] * last)[:last]
    for a in (1, 7, 16): cur[a] = [uni(0, 1) for _ in range(last)]
    for a in (4, 12, 13, 9, 20, 39, 40): cur[a] = [uni(0, 4) for _ in range(last)]
    cur[6] = [[uni(0, 1) for _ in range(3)] for _ in range(last)]
    for a in cur: at[a] = c.attr(a, 3 if a in VECS else 1, cur[a])
    i32(at[11], *cur[11])
    i32(B + 0x74, last, (last + 3) // 4); u64(B + 0x208, MAT); u64(B + 0x1c8, X + 0x6000); u64(B + 0x150, 0); w["values"] = 0; put(B + 0x40, [w["time"]] * 4)
    put(B + 0x58, [w["time"]]); u64(B + 0x2a0, 0)
    k = [uni(0.2, 3), uni(-0.3, 3), uni(0.3, 1.4)]; w["cps"][2][0] = k
    c.cp(2, *w["cps"][2][:4])
    for j, p in enumerate(w["cps"]): put(X + 0x6000 + 0x60 * j, p[0])
    eye = [uni(-300, 300) for _ in range(3)]; put(LAYER + 0x10, eye); u64(CTX + 0x48, B)
    u64(OBJ, vtable_of("C_OP_RenderGpuImplicit")); byte(OBJ + 0x1b8, 1); seed_thread(); H.heap[0] = HEAP + 0x60_0000; top[0] = BIG
    lit = lambda o, v: fix(o, v) if R.random() < 0.8 else fin(o)
    f = dict(m_bUsePerParticleRadius=flag(0x230, 0.6), m_nVertexCountKb=whole(0x234, R.choice([0, 170, 500, 5000])), m_nIndexCountKb=whole(0x238, R.choice([0, 287, 1000, 9000])),
             m_fGridSize=lit(0x240, uni(2, 9) if i % 6 else uni(4, 9)), m_fRadiusScale=lit(0x3b8, uni(1, 12) if R.random() < 0.9 else uni(-3, 0)), m_fIsosurfaceThreshold=lit(0x530, uni(0, 1.2)), m_nScaleCP=whole(0x6a8, R.choice([-1, -1, 2])))
    bias = R.choice([0.0, 0.0, uni(-20, 20)]); put(TINT, [1.0, 1.0, bias]); f["VisibilityInputs"] = dict(m_flCameraBias=bias)  # alpha, radius, bias
    for o in (0x240, 0x3b8, 0x530): i32(OBJ + o + 0x88, 0xc0)
    i32(TINT + 0xc0, *[1234] * 0xd0)  # the seeds lie in the context
    byte(CV + 0x58, 0); i32(MGR + 0x3f0, 1 << 30); i32(MGR + 0x400, 1 << 30); u64(MGR + 0x3b8, 0); i32(MGR + 0x3d0, 0x30000); i32(MGR + 0x3e0, 0x40000)
    uploads.clear(); consts.clear(); END[0] = False
    counter = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0]
    call(DRAW, OBJ, B if False else CTX)
    r = dict(eye=eye, fields=f, **w, drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - counter)
    r["cur"] = {a: v for a, v in cur.items() if a in {0, 3, 8, 11}}
    if not END[0]: return dict(r, out=None)
    if len(uploads[0]) > LIMIT[0]: return one(i)
    d, l = (list(struct.unpack("<%dI" % (len(b) // 4), b)) for b in uploads)
    assert consts[VERTS] == 0x30000 - 12 and consts[INDICES] == 0x40000 - 15
    return dict(r, out=dict(single=consts["single"], kb=consts["kb"], radius=consts["radius"], threshold=consts["threshold"], brick=consts[BRICK], origin=consts[ORIGIN], size=consts[SIZE], step=consts[STEP], dispatch=d, list=l))


def grow():
    """0x180012120 on a few requests in turn: the buffers' sizes after each."""
    RUN[0] = False; u.mem_write(0x180012bf0, b"\xc3"); u.mem_write(MGR, bytes(0x500)); i32(MGR + 0x3d0, 0x30000); i32(MGR + 0x3e0, 0x40000); out = []
    for _ in range(12):
        kb = [R.choice([0, 100, 192, 193, 400, 1024, 1025, 1 << 22, (1 << 22) + 300]), R.choice([0, 100, 256, 257, 700, 2048, 2049, 1 << 22])]
        i32(RC + 0x200 + 0x60, *kb); call(GROW, MGR, RC + 0x200); out.append([*kb, get(MGR + 0x3d0, 1)[0], get(MGR + 0x3e0, 1)[0]])
    return out


def tables():
    RUN[0] = False; made.clear(); u.mem_write(MGR, bytes(0x500)); call(SETUP, MGR)
    data = max(made, key=len)
    off = get(MGR + 0x440, 3)
    return dict(offsets=off, sizes=[get(MGR + 0x3d0, 1)[0], get(MGR + 0x3e0, 1)[0]], words=list(struct.unpack("<%dI" % (len(data) // 4), data)))


def write_tables(t, path):
    o = t["offsets"]; words = base64.b64encode(struct.pack("<%dI" % len(t["words"]), *t["words"])).decode()
    open(path, "w", newline="\n").write(f"""// Generated by tools/re/particles/implicit_emu.py --tables: the lookup buffer particles_20261124.dll 0x180010d80 makes for
// implicit_surface.vfx (the Transvoxel tables at 0x1804d0a50, repacked) and its three offsets, in words.
export const TRIANGLE_OFFSET = {o[0]}
export const CLASS_OFFSET = {o[1]}
export const VERTEX_OFFSET = {o[2]}
/** little-endian 32-bit words, base64 */
export const WORDS = '{words}'
""")


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "--tables": t = tables(); write_tables(t, a[2]); print(t["offsets"], t["sizes"], len(t["words"])); sys.exit()
    R.seed(int(a[3]) if len(a) > 3 else 20261223); out, err = dict(cases=[], grow=[]), {}
    for i in range(int(a[2]) if len(a) > 2 else 24):
        try: out["cases"].append(one(i))
        except Exception as e: s = f"{e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    out["grow"] = grow(); json.dump(out, open(a[1], "w"), separators=(",", ":")); done = [c["out"] for c in out["cases"] if c["out"]]
    print(len(out["cases"]), "cases", len(done), "drawn", sum(d["single"] for d in done), "single", sum(d["brick"] == 8 for d in done), "in bricks of 8", sum(len(d["dispatch"]) // 2 for d in done), "bricks", err or "")

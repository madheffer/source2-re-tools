"""C_OP_RenderModels' per-particle job (0x1802e2b20) and its new-particle call (0x1802e5aa0) out of particles_20261124.dll
in unicorn, on fields_emu.py's fake collection and fake scene objects that write down what they are told, for
web/src/features/particle-render/model-draws.test.ts.

    python render_models_emu.py <out.json> [rounds] [seed]   (HAMMER_BINARIES as for attr_emu.py)
"""
from fields_emu import *

JOB, CREATE = 0x1802e2b20, 0x1802e5aa0
X = HEAP + 0xa0_0000
CAP, CTX, FAKE, SCENE = X, X + 0x400, X + 0x1_0000, X + 0x2_0000
VT = X + 0x1000
calls, bounds = [], {}
rows = lambda at: get(at, 12)
arg = lambda uc, r: uc.reg_read(r)
RDX, R8 = UC_X86_REG_RDX, UC_X86_REG_R8
s32 = lambda v: struct.unpack("<i", struct.pack("<I", v & 0xffff_ffff))[0]


def slot(off, name, fn):
    """Slot `off` of the fake scene object: note (object, name, what `fn` reads)."""
    def h(uc):
        o = (uc.reg_read(UC_X86_REG_RCX) - FAKE) // 0x100
        v = fn(uc, o)
        if v is not None: calls.append([o, name, v])
    hook_import(VT + off, h)


def ret(v):
    def h(uc, o): uc.reg_write(UC_X86_REG_RAX, v(o) if callable(v) else v)
    return h


xmm1 = lambda uc, o: U32(xmm_f(1))
slot(0x08, "model", lambda uc, o: (arg(uc, RDX) - X - 0x8000) // 16 - 0x10)
slot(0x10, "handle", lambda uc, o: (u64(arg(uc, RDX), FAKE + 0x4000), uc.reg_write(UC_X86_REG_RAX, arg(uc, RDX)), None)[2])
slot(0x18, "get", ret(lambda o: 0x7000 + o))
slot(0x28, "skin", lambda uc, o: s32(arg(uc, RDX)))
slot(0x38, "sequence", lambda uc, o: s32(arg(uc, RDX)))
slot(0x48, "time", xmm1); slot(0x50, "rate", xmm1)
slot(0x58, "mask", lambda uc, o: str(arg(uc, RDX)))
slot(0x68, "group", lambda uc, o: [s32(arg(uc, RDX)), s32(arg(uc, R8))])
slot(0x70, "tint", lambda uc, o: get(arg(uc, RDX), 4))
slot(0x88, "matrix", lambda uc, o: rows(arg(uc, RDX)))
slot(0x90, "lod", lambda uc, o: s32(arg(uc, RDX))); slot(0x98, "material", lambda uc, o: None)
slot(0xa0, "type", lambda uc, o: s32(arg(uc, RDX))); slot(0xa8, "update", lambda uc, o: None)
slot(0xb0, "scene", ret(lambda o: SCENE + 0x200 * o)); slot(0xd8, "looping", lambda uc, o: None)
slot(0xe0, "enabled", lambda uc, o: arg(uc, RDX) & 0xff); slot(0xe8, "prune", lambda uc, o: None)
slot(0xf0, "submodel", lambda uc, o: s32(arg(uc, RDX)))
u64(FAKE + 0x4000, FAKE + 0x4100)


def model_bounds(uc):
    b = bounds[(uc.reg_read(UC_X86_REG_RCX) - 0x7000)]
    put(arg(uc, RDX), b[:3]); put(arg(uc, R8), b[3:])


stub(0x18037d450, model_bounds)
stub(0x18037cb40, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0xabcd))   # the default mesh-group mask
stub(0x18037d640, lambda uc: uc.reg_write(UC_X86_REG_RAX, 5))        # the mesh-group count
stub(0x1800128e0, lambda uc: calls.append([(uc.reg_read(UC_X86_REG_RCX) - SCENE) // 0x200, "var", [s32(arg(uc, RDX)), *get(arg(uc, R8), 4)]]))
SYS = X + 0x3000  # the scene system's fake, whose vf 0x458 / 0x3e8 say nothing; g_pSceneUtils makes the objects
for off in (0x458, 0x3e8, 0x3f8): hook_import(SYS + 0x10 + off, lambda uc: None)
u64(SYS, SYS + 0x10); u64(0x180655bf0, SYS)
UTIL, made = X + 0x4000, [0]
u64(UTIL, UTIL + 0x10); u64(0x180655c00, UTIL)


def make_object(uc):
    uc.reg_write(UC_X86_REG_RAX, FAKE + 0x100 * made[0]); made[0] += 1


hook_import(UTIL + 0x10 + 0x158, make_object)


def quad(at, v): put(at, [v] * 4)


def setup(kind):
    u.mem_write(Collection.ATTRS, bytes(0x8_0000))
    c, at, w = world(); first, n = w["first"], w["n"]; last = first + n; B, cur = c.BASE, w["cur"]
    i32(B + 0x78, (last + 3) // 4)
    for a in range(49):
        if a in at: continue
        if a in INTS: cur[a] = [R.randint(0, 9) for _ in range(last)]; at[a] = c.attr(a, 1, cur[a]); i32(at[a], *cur[a])
        else: cur[a] = some(last, (lambda: r3(1)) if a in VECS else (lambda: uni(0, 1)) if a in (1, 7, 16) else (lambda: uni(-5, 9))); at[a] = c.attr(a, 3 if a in VECS else 1, cur[a])
    u.mem_write(OBJ, bytes(0x4000)); u64(OBJ, vtable_of("C_OP_RenderModels")); byte(OBJ + 0x1b8, 1); seed_thread(); H.heap[0] = HEAP + 0x60_0000
    u64(B + 0x150, 0); w["values"] = 0; u64(B + 0x1d8, Q); put(B + 0x40, [w["time"]] * 4)
    calls.clear(); u.mem_write(SCENE, bytes(0x6000)); u.mem_write(CTX, bytes(0x100)); u.mem_write(CAP, bytes(0x200))
    for o in range(64): u64(FAKE + 0x100 * o, VT)
    return c, at, w


def job():
    """One job over every particle; the captures as the update 0x1802e16e0 makes them."""
    c, at, w = setup("job"); last, cur, B = w["first"] + w["n"], w["cur"], c.BASE
    # normals: unit ones, the axes, none at all
    for p in range(last):
        v = R.choice([[0.0, 0.0, 1.0], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0] * 3, r3(1), r3(1), r3(1)]); m = math.sqrt(sum(x * x for x in v))
        cur[21][p] = [F(x / m) if m else 0.0 for x in v]
        cur[6][p] = [uni(0, 1) for _ in range(3)]; cur[3][p] = R.choice([0.0, uni(0, 5), uni(0, 5)]); cur[18][p] = float(R.randint(-1, 7)); cur[9][p] = float(R.randint(0, 7))
    for a in (21, 6): at[a] = c.attr(a, 3, cur[a])
    for a in (3, 18, 9): at[a] = c.attr(a, 1, cur[a])
    sub = R.choice([18, 18, 18, 0x13, 9]); flat = R.random() < 0.15
    if flat and sub == 18: byte(B + 0x460 + 18, 0)
    attr = lambda o, *v: whole(o, R.choice(v)); small = R.random() < 0.6
    fields = dict(m_nBodyGroupField=attr(0x250, 9, 9, 13), m_nSubModelField=whole(0x254, sub), m_bIgnoreNormal=flag(0x258), m_bOrientZ=flag(0x259), m_bCenterOffset=flag(0x25a),
                  m_vecLocalOffset=vin(0x260, small), m_vecLocalRotation=vin(0x938, small), m_bIgnoreRadius=flag(0x1010, 0.3), m_nModelScaleCP=whole(0x1014, R.choice([-1, -1, 0, 2])),
                  m_vecComponentScale=vin(0x1018, small), m_bLocalScale=flag(0x16f0), m_flAnimationRate=fin(0x1700), m_bScaleAnimationRate=flag(0x1878), m_bResetAnimOnStop=flag(0x187a),
                  m_bManualAnimFrame=flag(0x187b, 0.3), m_nAnimationScaleField=attr(0x187c, 10, 3, 0x13), m_nAnimationField=attr(0x1880, 13, 9, 0x13), m_nManualFrameField=attr(0x1884, 8, 8 if flat else 18, 0x13),
                  m_nSkin=fin(0x1ae0), m_flRenderFilter=fin(0x1c70), m_flManualModelSelection=fin(0x1de8), m_bSuppressTint=flag(0x20c5, 0.2), m_nSubModelFieldType=whole(0x20c8, R.randint(0, 3)),
                  m_nAlpha2Field=attr(0x2640, 16, 7), m_nColorBlendType=whole(0x2d20, R.randint(0, 12)))
    byte(OBJ + 0x1ad8, 1); byte(OBJ + 0x2ee4, 0); i32(OBJ + 0x2ee0, 12000)
    if R.random() < 0.4: fields["m_vecLocalRotation"] = triple_lit(0x938, [0.0] * 3)
    if R.random() < 0.6: fields["m_vecComponentScale"] = triple_lit(0x1018, R.choice([[1.0] * 3, [0.0, 2.0, -1.0]]))
    # material variables: a scalar and a vector stream
    vs = [(R.choice([7, 3, 16]), uni(-2, 2)), (R.choice([6, 21, 0]), uni(-2, 2))]; L = LIST + 0x100
    i32(OBJ + 0x1c58, 2); u64(OBJ + 0x1c60, L); u64(OBJ + 0x2eb0, L + 0x80); i32(L + 0x80, 11, 22)
    for i, (a, k) in enumerate(vs): i32(L + 16 * i + 8, a); put(L + 16 * i + 12, [k])
    end = R.random() < 0.3; byte(B + 0x8c1, 0x40 if end else 0); byte(B + 0x8c0, 0); put(B + 0x5c, [F(w["time"] - 0.5)])
    # the control points' positions again (+0x1c8, 0x60 a point)
    u64(B + 0x1c8, X + 0x5000)
    for i, p in enumerate(w["cps"]): put(X + 0x5000 + 0x60 * i, p[0])
    fixed = R.choice([-1, 3]); put(CTX + 0x48, [1.0, 1.0, 1.0, 1.0, 0.0]); i32(CTX + 0x5c, fixed); byte(CTX + 0x68, fixed != -1)
    put(CTX + 0x6c, [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0]); byte(CTX + 0x9c, fields["m_bIgnoreNormal"])
    bounds.clear()
    for p in range(last): bounds[p] = [uni(-40, 0) for _ in range(3)] + [uni(0, 40) for _ in range(3)]
    PTRS = X + 0x6000
    for p in range(last): u64(PTRS + 8 * p, FAKE + 0x100 * p); u64(SCENE + 0x200 * p + 0xa8, SCENE + 0x200 * p)
    for i in range(4): u64(PTRS + 8 * (last + i), 0)
    scalars = dict(alphaScale=uni(0, 2), radiusScale=uni(-1, 3), rollScale=uni(-2, 2)); colour = [uni(0, 2) for _ in range(3)]
    P = X + 0x7000
    ints = {0: last + 4, 1: 1, 2: last}
    for i in ints: i32(P + 16 * i, ints[i]); u64(CAP + 8 * i, P + 16 * i)
    ptr = lambda i, v: (u64(P + 16 * i, v), u64(CAP + 8 * i, P + 16 * i))
    u64(CAP + 24, OBJ); ptr(4, B); ptr(5, SEED); ptr(6, CTX); ptr(7, PTRS)
    for i, v in ((8, scalars["alphaScale"]), (9, scalars["radiusScale"]), (10, 1e-4), (11, scalars["rollScale"]), (12, 57.29578)):
        quad(P + 0x400 + 16 * i, F(v)); u64(CAP + 8 * i, P + 0x400 + 16 * i)
    put(P + 0x610, colour); call(0x1800a0630, 0, P + 0x600, fields["m_nColorBlendType"], P + 0x610)
    u64(CAP + 8 * 13, P + 0x600); u64(CAP + 8 * 14, P + 0x600)
    byte(P + 0x620, 0); u64(CAP + 8 * 15, P + 0x620); i32(P + 0x630, 0); ptr(17, 0); u64(CAP + 8 * 16, P + 0x630); u64(CAP + 8 * 18, P + 0x630)
    byte(P + 0x640, 1); u64(CAP + 8 * 19, P + 0x640); ptr(20, SCENE + 0x5f00)
    counter = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0]
    call(JOB, CAP, 0)
    w["cur"] = {a: v for a, v in cur.items() if a in {v for v in _attrs(fields)} | {0, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 16, 18, 20, 21, *[a for a, _ in vs]}}
    return dict(fields=fields, **w, **scalars, scale=colour, vars=vs, endcap=end, flat=flat and sub == 18, seq=fixed, bounds=[bounds[p] for p in range(last)], calls=[x[:] for x in calls],
                drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - counter)


def _attrs(f):
    if isinstance(f, dict):
        for n, v in f.items():
            if n == "attr" and isinstance(v, int): yield v
            else: yield from _attrs(v)
    elif isinstance(f, list):
        for v in f: yield from _attrs(v)


def triple_lit(o, v):
    f = vin(o, False); f.update(type=0, literal=v); i32(OBJ + o + 0x10, 0); put(OBJ + o + 0x14, v)
    return f


def create():
    """vf 0x190 for the new particles: which model each gets, and the numbers it draws."""
    c, at, w = setup("create"); B = c.BASE; last = w["first"] + w["n"]
    n = R.choice([0, 1, 2, 4, 6]); L = LIST + 0x100; lst = [[R.choice([0, 1, 1, 1]) and 0x10 + i, R.choice([0.0, 1.0, 1.0, uni(0, 9), -1.0])] for i in range(n)]
    i32(OBJ + 0x238, n); u64(OBJ + 0x240, L)
    for i, (m, k) in enumerate(lst): u64(L + 16 * i, X + 0x8000 + 16 * m if m else 0); put(L + 16 * i + 8, [k]); u64(X + 0x8000 + 16 * m, 1)
    fields = dict(m_flManualModelSelection=fin(0x1de8) if R.random() < 0.6 else fix(0x1de8, R.choice([-1.0, 1.0, 9.0])))
    u64(B + 0x1e0, X + 0xa000); u64(X + 0xa0b8, 1); i32(OBJ + 0x2ee0, 40); at_objs = X + 0x6000; u.mem_write(at_objs, bytes(0x400)); u64(B + 0x2d8 + 8 * 40, at_objs); u64(B + 0x208, 0); i32(OBJ + 0x1f70, 0); made[0] = 0
    # the seeds lie in the context, behind what the class keeps there
    i32(OBJ + 0x1de8 + 0x88, 0xc0); i32(CTX + 0xc0, *[1234] * 0xd0)
    counter = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0]
    call(CREATE, OBJ, B, w["first"], w["n"], (CTX,))
    got = [-1] * w["n"]
    for o, name, v in calls:
        if name == "model": got[(next(i for i in range(w["n"]) if struct.unpack("<Q", u.mem_read(at_objs + 8 * (w["first"] + i), 8))[0] == FAKE + 0x100 * o))] = v
    w["cur"] = {a: v for a, v in w["cur"].items() if a in {v for v in _attrs(fields)} | {0, 2, 3, 8, 11, 21}}
    return dict(fields=fields, **w, list=lst, chosen=got, drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - counter)


if __name__ == "__main__":
    a = sys.argv; R.seed(int(a[3]) if len(a) > 3 else 20261223); out, err = dict(job=[], create=[]), {}
    for _ in range(int(a[2]) if len(a) > 2 else 12):
        for name, f in (("job", job), ("create", create)):
            try: out[name].append(f())
            except Exception as e: s = f"{name} {e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print({k: len(v) for k, v in out.items()}, "cases", err or "")

"""Run particles 20261124's cable buffer half of C_OP_RenderCables in unicorn on random cables; writes the cases for
web/src/features/particle-render/cable-buffers.test.ts (and cable-tess / cable-draws / cable-static tests).

    python cable_emu.py <out.json> [cases]    (HAMMER_BINARIES = the folder holding particles / tier0 20261124)

- the static buffers: FUN_1800c2cc0 (with FUN_1800c8890) and FUN_1800c2580 run once; their locked buffers are hashed
  at unlock (vf 0x1f8 / 0x1e8), DAT_18065c660 and the DAT_18065b600 lists are read back after;
- per case: FUN_1800c46e0 (segments, then FUN_1800c4fe0: frames, vertex and instance buffers through DAT_180655bf0
  vf 0x2c8), FUN_1800c71f0 (tessellation, roundness, visibility) and FUN_1800c7e90 (both paths: param_9 = 0 indexed,
  1 meshlets; FUN_1800c3700's material vars);
- the renderer float inputs are stubbed at FUN_18005b350 (out[0] → the literal, out+0x40 = 0) and FUN_1800c4a80
  (returns the literal); the colour / vector inputs at FUN_1800bfa20 (ret, remembers the input) and FUN_1800bf090
  (writes the value to every lane); FUN_1800a3240 / 0x1800a3340 are a ret; FUN_1800128e0 is recorded;
- the rsqrtss sites (0x1800c496e, 0x1800c53ca, 0x1800c79ff, 0x1800c7bcf) run natively; V_sinf / V_cosf / V_log2_uint
  run natively from tier0; the cvars are fake ConVar handles (value at +0x58).
"""
import ctypes, hashlib, json, os, random, struct, sys
import pefile
import emu_base
from emu_base import BIN, Collection, call, put, u, SCR, HEAP, set_xmm_f, xmm_f
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9,
                               UC_X86_REG_RIP, UC_X86_REG_RAX)

_t0 = ctypes.WinDLL(os.path.join(BIN, "tier0_20261124.dll"))
for n, rt, at in (("V_sinf", ctypes.c_float, [ctypes.c_float]), ("V_cosf", ctypes.c_float, [ctypes.c_float]),
                  ("V_log2_uint", ctypes.c_int, [ctypes.c_uint32])):
    getattr(_t0, n).restype, getattr(_t0, n).argtypes = rt, at

PE = emu_base.P
PE.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
STUB, OBJ, BIG = 0x6400_0000, 0x6500_0000, 0x1_0000_0000
u.mem_map(STUB, 0x10000); u.mem_write(STUB, b"\xc3" * 0x10000)
u.mem_map(OBJ, 0x10_0000); u.mem_map(BIG, 0x1000_0000)
RET = STUB + 0xff00
for e in PE.DIRECTORY_ENTRY_IMPORT:
    for i in e.imports: u.mem_write(i.address, struct.pack("<Q", RET))
heap = [BIG]


def alloc(n):
    at = heap[0]; heap[0] += (n + 0x3f) & ~0x1f
    u.mem_write(at, bytes(n)); return at


def ret(uc, val=None):
    sp = uc.reg_read(UC_X86_REG_RSP)
    uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0]); uc.reg_write(UC_X86_REG_RSP, sp + 8)
    if val is not None: uc.reg_write(UC_X86_REG_RAX, val & 0xffff_ffff_ffff_ffff)


def args(uc, n):
    regs = [uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)]
    sp = uc.reg_read(UC_X86_REG_RSP)
    return (regs + [struct.unpack("<Q", uc.mem_read(sp + 0x28 + 8 * k, 8))[0] for k in range(max(0, n - 4))])[:n]


def at_entry(addr, fn): u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: fn(uc), begin=addr, end=addr)


# fake objects: object k at OBJ + k·0x1000 (vtable at +0x800), slot s → STUB + k·0x100 + s
objs = []


def fake(handlers):
    k = len(objs); this = OBJ + k * 0x1000; vt = this + 0x800
    u.mem_write(this, struct.pack("<Q", vt))
    u.mem_write(vt, b"".join(struct.pack("<Q", STUB + k * 0x100 + s) for s in range(0x100)))
    objs.append(handlers); return this


def dispatch(uc, a, size, d):
    k, s = divmod(a - STUB, 0x100)
    if a == RET or k >= len(objs): return
    h = objs[k].get(s * 8)
    ret(uc, (h(uc) if h else 0) or 0)


u.hook_add(UC_HOOK_CODE, dispatch, begin=STUB, end=STUB + 0xfeff)


def imp(slot, fn):
    stub = STUB + 0xf000 + 16 * imp.n; imp.n += 1
    u.mem_write(slot, struct.pack("<Q", stub)); at_entry(stub, fn)
imp.n = 0


def calc_count(uc): ret(uc, max(uc.reg_read(UC_X86_REG_R8) & 0xffffffff, 2 * (uc.reg_read(UC_X86_REG_RCX) & 0xffffffff), 4))


def vec_alloc(uc):
    old, new, oldb = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9)
    at = alloc(new)
    if old and oldb: uc.mem_write(at, bytes(uc.mem_read(old, min(oldb, new))))
    ret(uc, at)


imp(0x180467920, calc_count)
imp(0x180467930, vec_alloc)
imp(0x1804679b8, lambda uc: (_ for _ in ()).throw(RuntimeError("UtlVectorMemory_FailedAllocation")))
imp(0x1804677d8, lambda uc: (set_xmm_f(0, _t0.V_sinf(xmm_f(0))), ret(uc)))
imp(0x1804677c8, lambda uc: (set_xmm_f(0, _t0.V_cosf(xmm_f(0))), ret(uc)))
imp(0x180467568, lambda uc: ret(uc, _t0.V_log2_uint(uc.reg_read(UC_X86_REG_RCX) & 0xffffffff)))
MA = alloc(0x200)
u.mem_write(0x180467980, struct.pack("<Q", MA))
u.mem_write(MA, struct.pack("<QQ", MA + 0x10, 0)); u.mem_write(MA + 0x10, struct.pack("<QQ", MA + 0x20, 0)); u.mem_write(MA + 0x20, struct.pack("<Q", RET) * 16)

# rsqrtss natively (unicorn computes it exactly)
_rs = []


def native_rsqrtss(addr, dst, src):
    assert bytes(u.mem_read(addr, 4)) == bytes([0xF3, 0x0F, 0x52, 0xC0 | (dst << 3) | src]), hex(addr)
    code = bytes([0x0F, 0x10, 0x01, 0x0F, 0x10, 0x0A, 0xF3, 0x0F, 0x52, 0xC8, 0x0F, 0x11, 0x0A, 0xC3])
    at = emu_base._stubs + 16 * emu_base._nstub[0]; emu_base._nstub[0] += 1
    ctypes.memmove(at, code, len(code))
    fn = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(at)
    a_, b_ = (ctypes.c_uint8 * 16)(), (ctypes.c_uint8 * 16)()

    def hook(uc, a, size, data):
        ctypes.memmove(a_, uc.reg_read(emu_base.XMM[src]).to_bytes(16, "little"), 16)
        ctypes.memmove(b_, uc.reg_read(emu_base.XMM[dst]).to_bytes(16, "little"), 16)
        fn(ctypes.addressof(a_), ctypes.addressof(b_))
        uc.reg_write(emu_base.XMM[dst], int.from_bytes(bytes(b_), "little"))
        uc.reg_write(UC_X86_REG_RIP, a + size)
    u.hook_add(UC_HOOK_CODE, hook, begin=addr, end=addr); _rs.append((hook, fn))


for a, d_, s_ in ((0x1800c496e, 2, 3), (0x1800c53ca, 1, 2), (0x1800c79ff, 0, 3), (0x1800c7bcf, 0, 3)): native_rsqrtss(a, d_, s_)

rec = {"calls": []}


def log(name, *vals): rec["calls"].append([name] + list(vals))


# --- the static buffers -------------------------------------------------------------------------------------------
locks = {}


def lock(uc):
    this, h, size, out = args(uc, 4)
    at = alloc(size); locks[h] = (at, size); uc.mem_write(out, struct.pack("<Q", at)); return 1


def unlock(uc):
    this, h, size = args(uc, 3)
    at, _ = locks[h]
    rec.setdefault("static", {})["%x" % h] = {"bytes": size, "sha256": hashlib.sha256(bytes(uc.mem_read(at, size))).hexdigest()}


handles = iter(range(0x1001, 0x2000))
DEV2 = fake({})
DEV = fake({0x1f0: lock, 0x1e0: lock, 0x1f8: unlock, 0x1e8: unlock, 0x3a0: lambda uc: DEV2})
RD = fake({0x118: lambda uc: next(handles), 0x128: lambda uc: next(handles), 0xc0: lambda uc: 0x7a8,
           0x178: lambda uc: 0xAAAA0000_00000178, 0x180: lambda uc: 0xBBBB0000_00000180})
u.mem_write(0x180655ba0, struct.pack("<Q", RD))


def run_static():
    call(0x1800c2cc0, DEV); call(0x1800c2580, DEV)
    st = rec["static"]
    ranges = list(struct.unpack("<36i", u.mem_read(0x18065c660, 36 * 4)))
    lists = []
    for k in range(36):
        cnt, = struct.unpack("<i", u.mem_read(0x18065b600 + 24 * k, 4))
        ptr, = struct.unpack("<Q", u.mem_read(0x18065b608 + 24 * k, 8))
        lists.append(hashlib.sha256(bytes(u.mem_read(ptr, 16 * cnt)) if cnt else b"").hexdigest() + ":%d" % cnt)
    hs = {k: struct.unpack("<Q", u.mem_read(a, 8))[0] for k, a in (("vb", 0x18065c648), ("ib", 0x18065c658), ("vbm", 0x18065c650), ("ibm", 0x18065c640))}
    return {"vb": st["%x" % hs["vb"]], "ib": st["%x" % hs["ib"]], "vbMeshlets": st["%x" % hs["vbm"]],
            "ibMeshlets": st["%x" % hs["ibm"]], "ranges": ranges, "lists": lists}


# --- per-frame ----------------------------------------------------------------------------------------------------
FRAME, BASE, ID = 7, 0x40, 0x123
dyn = {}


def rs_alloc(uc):
    this, ni, nv, pid, pvb = args(uc, 5)
    inst = alloc(ni * 32); vb = alloc(nv * 48)
    uc.mem_write(inst + 4, struct.pack("<i", BASE))
    uc.mem_write(pid, struct.pack("<i", ID)); uc.mem_write(pvb, struct.pack("<Q", vb))
    dyn.update(inst=inst, ni=ni, vb=vb, nv=nv); return inst


def rs_meshlets(uc):
    this, units, poff = args(uc, 3)
    at = alloc(units * 8 + 16); dyn.update(desc=at, units=units)
    uc.mem_write(poff, struct.pack("<I", dyn["off"])); return at


RS = fake({0x2b0: lambda uc: FRAME, 0x2c8: rs_alloc, 0x2d8: rs_meshlets,
           0x2b8: lambda uc: log("bindDynamic", *[x & 0xffffffff for x in args(uc, 5)[2:4]])})
u.mem_write(0x180655bf0, struct.pack("<Q", RS))
MS = fake({0x78: lambda uc: log("material")})
u.mem_write(0x180655b28, struct.pack("<Q", MS))
RC = fake({0x248: lambda uc: log("ib", args(uc, 2)[1]), 0x268: lambda uc: log("vb", args(uc, 3)[2]),
           0x130: lambda uc: log("constants", list(struct.unpack("<16I", uc.mem_read(args(uc, 2)[1], 64)))),
           0x2f0: lambda uc: log("draw", *[x & 0xffffffff for x in args(uc, 8)[1:]]),
           0x4b0: lambda uc: log("dispatch", *[x & 0xffffffff for x in args(uc, 3)[1:]])})
REN_VT = fake({0xd0: lambda uc: 0})
CV = alloc(0x1000)
CVARS = {0x18065b578: 0, 0x18065b5b8: 0x100, 0x18065b5d8: 0x200, 0x18065b968: 0x300}
for slot, off in CVARS.items(): u.mem_write(slot, struct.pack("<Q", CV + off))

fin = {}
vin = {}
last_vec = [None]


def first_value(uc):
    out, inp = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX)
    at = alloc(32); put(at, [fin[inp]] * 4)
    uc.mem_write(out, struct.pack("<Q", at)); uc.mem_write(out + 0x40, bytes(8)); ret(uc)


at_entry(0x18005b350, first_value)
at_entry(0x1800c4a80, lambda uc: (set_xmm_f(0, fin[uc.reg_read(UC_X86_REG_RDX)]), ret(uc)))
at_entry(0x1800a3240, ret)
at_entry(0x1800a3340, ret)
at_entry(0x1800bfa20, lambda uc: (last_vec.__setitem__(0, uc.reg_read(UC_X86_REG_R8)), ret(uc)))


def vec_eval(uc):
    x, y, z = vin[last_vec[0]]
    put(uc.reg_read(UC_X86_REG_RCX) + 0x30, [x] * 4 + [y] * 4 + [z] * 4); ret(uc)


at_entry(0x1800bf090, vec_eval)
at_entry(0x1800128e0, lambda uc: (log("set", uc.reg_read(UC_X86_REG_RDX) & 0xffffffff, list(struct.unpack("<4I", uc.mem_read(uc.reg_read(UC_X86_REG_R8), 16)))), ret(uc)))

B = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
FB = lambda b: struct.unpack("<f", struct.pack("<I", b))[0]


def rf(rng, lo, hi): return FB(B(rng.uniform(lo, hi)))


def rnd_case(rng):
    n = rng.choice([2, 2, 3, 4, 5, 8, 13, 24, 40])
    p, d, pts = [rng.uniform(-500, 500) for _ in range(3)], [rng.uniform(-1, 1) for _ in range(3)], []
    for i in range(n):
        pts.append([FB(B(x)) for x in p])
        r = rng.random()
        if r < 0.1: continue                                            # a repeated point (zero segment)
        if r < 0.3: d = [rng.uniform(-1, 1) for _ in range(3)]          # a sharp bend
        elif r < 0.5: d = [x + rng.uniform(-0.01, 0.01) for x in d]       # nearly straight
        else: d = [x + rng.uniform(-0.4, 0.4) for x in d]
        step = rng.choice([0.001, 1, 10, 50, 300])
        p = [p[k] + d[k] * step for k in range(3)]
    fov = rng.choice([-1.0, rf(rng, 30, 110)])
    planes = []
    for g in range(2):
        nrm = [[rng.uniform(-1, 1) for _ in range(3)] for _ in range(4)]
        blk = [nrm[l][0] for l in range(4)] + [nrm[l][1] for l in range(4)] + [nrm[l][2] for l in range(4)]
        blk += [rng.uniform(-400, 100) for _ in range(4)] + [0.0] * 12
        blk += [abs(nrm[l][0]) for l in range(4)] + [abs(nrm[l][1]) for l in range(4)] + [abs(nrm[l][2]) for l in range(4)]
        if g == 1:
            for k in (2, 3, 6, 7, 10, 11, 14, 15, 30, 31, 34, 35, 38, 39): blk[k] = 0.0
        planes += [FB(B(x)) for x in blk]
    c = {
        "n": n, "xyz": pts, "prev": [[FB(B(x + rng.uniform(-3, 3))) for x in q] for q in pts],
        "radius": [rng.choice([rf(rng, -2, 40), rf(rng, 0, 5), 0.0]) for _ in range(n)],
        "tint": [[rf(rng, -0.1, 1.3) for _ in range(3)] for _ in range(n)], "alpha": [rf(rng, -0.2, 1.3) for _ in range(n)],
        "radiusScale": rng.choice([rf(rng, -1, 3), 1.0, rf(rng, 0, 2)]) if rng.random() < 0.92 else 0.0,
        "alphaScale": rng.choice([rf(rng, 0, 2), 1.0, rf(rng, 0, 0.1)]) if rng.random() < 0.92 else 0.0,
        "colorScale": [rf(rng, 0, 2) for _ in range(3)], "blend": rng.randrange(13), "caps": rng.random() < 0.5,
        "capRoundness": rf(rng, -0.5, 2.5), "capOffset": rf(rng, -0.5, 2.5), "tessScale": rf(rng, 0, 3),
        "minTess": rng.randrange(-2, 9), "maxTess": rng.choice([rng.randrange(0, 200), 128, 256]),
        "roundness": rng.randrange(-1, 5), "forceRoundnessFixed": rng.random() < 0.3,
        "boundsScale": rng.choice([FB(0x3f99999a), rf(rng, 0.5, 3)]), "dynamicRoundness": rng.random() < 0.5,
        "roundnessThreshold": rng.choice([20, rng.randrange(1, 40)]), "culling": rng.choice([0, 1, 1]),
        "eye": [rf(rng, -600, 600) for _ in range(3)], "fov": fov, "orthoWidth": rf(rng, 10, 5000),
        "projScale": FB(B(1 / __import__("math").tan(fov * 0.5 * 0.017453292))) if fov != -1 else 0.0,
        "viewWidth": rng.randrange(100, 4000), "layerWidth": rng.randrange(100, 4000), "layer": rng.random() < 0.7,
        "planes": planes,
        "uv": {k: rng.choice([rf(rng, -50, 50), rf(rng, 0, 1), 0.0]) for k in ("colorU", "colorV", "normalU", "normalV", "perSegment", "circumference")},
        "repetition": rng.randrange(2), "meshlets": rng.random() < 0.5, "offset": rng.randrange(0, 9),
        "floatVars": [[rng.randrange(1 << 32), rf(rng, -5, 5)] for _ in range(rng.randrange(3))],
        "vecVars": [[rng.randrange(1 << 32), [rf(rng, -5, 5) for _ in range(3)]] for _ in range(rng.randrange(3))],
    }
    return c


UVOFF = {"colorU": 0x1078, "colorV": 0xf00, "normalU": 0x1368, "normalV": 0x11f0, "perSegment": 0xc10, "circumference": 0xd88}


def run(c):
    heap[0] = BIG + 0x100_0000
    rec["calls"] = []; fin.clear(); vin.clear(); dyn.clear(); dyn["off"] = c["offset"]
    n = c["n"]
    col = Collection(); u.mem_write(col.BASE + 0x74, struct.pack("<i", n))
    col.attr(0, 3, c["xyz"]); col.attr(2, 3, c["prev"]); col.attr(3, 1, c["radius"]); col.attr(6, 3, c["tint"]); col.attr(7, 1, c["alpha"])
    R = alloc(0x1600); u.mem_write(R, struct.pack("<Q", REN_VT + 0x800))
    fin[R + 0x230] = c["radiusScale"]; fin[R + 0x3a8] = c["alphaScale"]; vin[R + 0x520] = c["colorScale"]
    for k, o in UVOFF.items(): fin[R + o] = c["uv"][k]
    u.mem_write(R + 0xbf8, struct.pack("<i", c["blend"])); u.mem_write(R + 0xc08, struct.pack("<i", c["repetition"]))
    u.mem_write(R + 0x14e0, bytes([c["caps"]])); put(R + 0x14e4, [c["capRoundness"], c["capOffset"], c["tessScale"]])
    u.mem_write(R + 0x14f0, struct.pack("<3i", c["minTess"], c["maxTess"], c["roundness"]))
    u.mem_write(R + 0x14fc, bytes([c["forceRoundnessFixed"]]))
    for cnt_at, ent, vars_, tok_at in ((0x1568, 0x180, c["floatVars"], 0x1578), (0x1588, 0x6e0, c["vecVars"], 0x1598)):
        m = len(vars_)
        data, toks = alloc(ent * max(m, 1)), alloc(4 * max(m, 1))
        u.mem_write(R + cnt_at, struct.pack("<iiQ", m, m, data)); u.mem_write(R + tok_at, struct.pack("<iiQ", m, m, toks))
        for k, (tok, val) in enumerate(vars_):
            u.mem_write(toks + 4 * k, struct.pack("<I", tok))
            (fin if ent == 0x180 else vin)[data + ent * k + 8] = val
    put(CV + 0, [c["boundsScale"]]); put(CV + 0x58, [c["boundsScale"]])
    u.mem_write(CV + 0x158, struct.pack("<i", c["roundnessThreshold"])); u.mem_write(CV + 0x258, struct.pack("<i", c["culling"]))
    u.mem_write(CV + 0x358, bytes([c["dynamicRoundness"]]))
    view = alloc(0xd00); put(view + 0x10, c["eye"]); put(view + 0x28, [c["fov"]]); put(view + 0x38, [c["orthoWidth"]])
    put(view + 0x40, c["planes"]); put(view + 0x420, [c["projScale"]]); u.mem_write(view + 0xc8c, struct.pack("<i", c["viewWidth"]))
    layer = alloc(0x700); u.mem_write(layer + 0x1c, struct.pack("<i", c["layerWidth"]))
    cache = alloc(0x300); u.mem_write(cache + 0x2a4, struct.pack("<i", -1))
    segs = alloc(16 * n); u.mem_write(cache + 0x2b0, struct.pack("<iiQ", n - 1, n - 1, segs))
    ctx = alloc(0x80); stats = alloc(0x200)
    u.mem_write(ctx, struct.pack("<QQQQ", RC, view, layer if c["layer"] else 0, stats))
    u.mem_write(ctx + 0x48, struct.pack("<Q", col.BASE)); u.mem_write(ctx + 0x68, struct.pack("<Q", cache))
    out = {}
    call(0x1800c46e0, R, ctx, cache)
    out["segments"] = list(struct.unpack("<%dI" % (4 * (n - 1)), u.mem_read(segs, 16 * (n - 1))))
    out["id"], = struct.unpack("<i", u.mem_read(cache + 0x2a4, 4))
    out["vertices"] = list(struct.unpack("<%dI" % (12 * dyn["nv"]), u.mem_read(dyn["vb"], 48 * dyn["nv"]))) if "vb" in dyn else []
    out["instances"] = list(struct.unpack("<%dI" % (8 * dyn["ni"]), u.mem_read(dyn["inst"], 32 * dyn["ni"]))) if "inst" in dyn else []
    tv, vv = alloc(16), alloc(16)
    tess, vis = alloc(8 * n), alloc(n)
    u.mem_write(tv, struct.pack("<iiQ", n, n, tess)); u.mem_write(vv, struct.pack("<iiQ", n - 1, n - 1, vis))
    out["any"] = call(0x1800c71f0, R, ctx, tv, vv) & 0xff
    out["tess"] = list(struct.unpack("<%di" % (2 * n), u.mem_read(tess, 8 * n)))
    out["visible"] = list(u.mem_read(vis, n - 1))
    if not c["layer"]: u.mem_write(ctx + 0x10, struct.pack("<Q", layer))
    rec["calls"] = []
    call(0x1800c7e90, R, ctx, ID, tv, stack=(vv, 0x6666, 0x7777, 0, int(c["meshlets"])))
    out["calls"] = rec["calls"]
    if "desc" in dyn:
        d = [x for x in out["calls"] if x[0] == "dispatch"]
        total = d[0][1] if d else 0
        at = dyn["desc"] + (8 if c["offset"] & 1 else 0)
        out["descriptors"] = list(struct.unpack("<%dI" % (4 * total), u.mem_read(at, 16 * total)))
    return out


def bits(c):
    """the case with every float as its bit pattern"""
    def conv(v):
        if isinstance(v, float): return B(v)
        if isinstance(v, list): return [conv(x) for x in v]
        if isinstance(v, dict): return {k: conv(x) for k, x in v.items()}
        return v
    return conv(c)


if __name__ == "__main__":
    out = {"static": run_static(), "cases": []}
    rng = random.Random(0xCAB1E)
    for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 200):
        c = rnd_case(rng)
        out["cases"].append({"in": bits(c), "out": run(c)})
    json.dump(out, open(sys.argv[1], "w"))
    print("cases", len(out["cases"]), "built", sum(1 for x in out["cases"] if x["out"]["id"] != -1))

"""Run C_OP_RenderOmni2Light's draw (particles_20261124.dll 0x1802f10a0) in unicorn on fields_emu.py's fake collection, with a
query that writes down the lights it is asked for (vf 0x120: a 300-byte description and a 3x4 transform). For
web/src/features/particle-render/omni2-light.test.ts.

    python omni2_light_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES as for attr_emu.py)
"""
from fields_emu import *

DRAW = 0x1802f10a0
X = HEAP + 0xa0_0000
CTX, SLOTS, LIGHTS, SYS = X, X + 0x1000, X + 0x4000, X + 0x8000
lights = []


def next_up(x):
    if x == 0: return struct.unpack("<f", struct.pack("<I", 1))[0]
    b = struct.unpack("<i", struct.pack("<f", x))[0]
    return struct.unpack("<f", struct.pack("<i", b + (1 if x > 0 else -1)))[0]


def make_light(uc):
    d, m = uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9)
    lights.append(dict(desc=get(d, 75), kind=uc.mem_read(d + 0xec, 1)[0], transform=get(m, 12)))
    uc.reg_write(UC_X86_REG_RAX, 0)


hook_import(Q + 0x10 + 0x218, lambda uc: uc.reg_write(UC_X86_REG_RAX, 1))
hook_import(Q + 0x10 + 0x120, make_light)
hook_import(Q + 0x10 + 0x128, lambda uc: None)
u64(SYS, SYS + 0x10); u64(0x180655bf0, SYS)
hook_import(SYS + 0x10 + 0x1f8, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0xffff_ffff))
for slot_, name in ((0x1804677c8, "V_cosf"), (0x1804677d8, "V_sinf"), (0x180467268, "V_tanf"), (0x180467660, "V_acosf"), (0x180467320, "V_atanf")):
    fn_ = getattr(H._t0, name); fn_.restype, fn_.argtypes = ctypes.c_float, [ctypes.c_float]
    hook_import(slot_, lambda uc, fn_=fn_: set_xmm_f(0, fn_(xmm_f(0))))
_t0 = H._t0; _t0.V_atan2f.restype, _t0.V_atan2f.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
hook_import(0x1804674e0, lambda uc: set_xmm_f(0, _t0.V_atan2f(xmm_f(0), xmm_f(1))))
# the CRT's nextafterf, whose range error (out of 0) would look for a thread's errno
stub(0x18043949c, lambda uc: set_xmm_f(0, next_up(xmm_f(0)) if xmm_f(1) > xmm_f(0) else -next_up(-xmm_f(0)) if xmm_f(1) < xmm_f(0) else xmm_f(1)))
native_in(0x18035d720); native_in(DRAW)


def one():
    u.mem_write(Collection.ATTRS, bytes(0x8_0000)); c, at, w = world(); B, cur = c.BASE, w["cur"]; n = w["first"] + w["n"]
    cur[0] = [[uni(-90, 90) for _ in range(3)] for _ in range(n)]
    cur[6] = [R.choice([[1.0] * 3, [uni(0, 1) for _ in range(3)], [uni(0, 1) for _ in range(3)]]) for _ in range(n)]; cur[7] = [R.choice([1.0, uni(0, 1)]) for _ in range(n)]
    cur[21] = [R.choice([[0.0, 0.0, 1.0], [0.0] * 3, [0.0, 0.0, -2.0], r3(2), r3(2)]) for _ in range(n)]
    for a in (4, 12, 20): cur[a] = [R.choice([0.0, uni(-4, 4)]) for _ in range(n)]
    cur[11] = list(range(n))
    for a in (0, 6, 7, 21, 4, 12, 20, 11): at[a] = c.attr(a, 3 if a in (0, 6, 21) else 1, cur[a])
    i32(at[11], *cur[11])
    i32(B + 0x74, n, (n + 3) // 4); u64(B + 0x1d8, Q); u64(B + 0x3b8, LIGHTS); i32(B + 0x8bc, 0); u64(B + 0x1e0, X + 0xa000); u64(X + 0xa0b8, 1)
    u.mem_write(OBJ, bytes(0x4000)); u64(OBJ, vtable_of("C_OP_RenderOmni2Light")); seed_thread(); H.heap[0] = HEAP + 0x60_0000
    u.mem_write(CTX, bytes(0x100)); u.mem_write(SLOTS, bytes(0x2000)); slots = R.choice([64, 64, 3]); i32(CTX, slots); u64(CTX + 8, SLOTS)
    put(CTX + 0x20, [1.0] * 4); byte(CTX + 0x34, 1)
    kind, unit_ = R.randint(0, 2), R.randint(0, 1); pick = lambda o, *v: fix(o * 8, R.choice(v))
    k = dict(m_nLightType=whole(0x46 * 8, kind), m_vColorBlend=vin(0x47 * 8, False), m_nColorBlendType=whole(0x122 * 8, R.randint(0, 12)), m_flLightStyleTime=pick(0x124, 0.0),
             m_nBrightnessUnit=whole(0x153 * 8, unit_), m_flBrightnessLumens=pick(0x154, 0.0, 350.0, uni(1, 4000), uni(1, 4000)), m_flBrightnessCandelas=pick(0x183, 1000.0, uni(1, 4000), uni(1, 4000)),
             m_bCastShadows=flag(0x1b2 * 8, 0.3), m_flBounceScale=pick(0x1b3, 1.0), m_flFogScale=pick(0x1e3, 1.0), m_flLuminaireRadius=pick(0x212, 1.0, uni(0.5, 9)),
             m_nOrientationType=whole(0x241 * 8, R.randint(0, 4)), m_vNormal=vin(0x242 * 8, False), m_vTarget=vin(0x31d * 8, False),
             m_flFOVAngle=pick(0x3f8, 30.0, uni(-3, 95)), m_flBarnShape=pick(0x427, 1.0, 0.0, uni(0, 1)), m_flBarnNearSizeX=pick(0x456, 1.0, uni(0.5, 9), 0.5 if unit_ else -1.0), m_flBarnNearSizeY=pick(0x485, 1.0, uni(0.5, 9)),
             m_flBarnSoftX=pick(0x4b4, 0.25, uni(-1, 2)), m_flBarnSoftY=pick(0x4e3, 0.25, uni(-1, 2)), m_flSkirt=pick(0x512, 0.1, 1.0, 0.0, uni(0, 1)), m_flRange=pick(0x541, 512.0, 128.0, uni(-20, 600)),
             m_flInnerConeAngle=pick(0x570, 180.0, uni(-9, 190), uni(0, 90)), m_flOuterConeAngle=pick(0x59f, 180.0, uni(-9, 190), uni(0, 90)))
    # the vector inputs: a colour, the particle's normal or a literal, a literal target (sometimes on a particle)
    k["m_vColorBlend"].update(type=0, literal=R.choice([[1.0] * 3, [uni(0, 1) for _ in range(3)]])); k["m_vNormal"].update(R.choice([dict(type=0, literal=r3(3)), dict(type=3, attr=21, scale=[1.0] * 3)]))
    k["m_vTarget"].update(type=0, literal=R.choice([r3(200), list(cur[0][0])]))
    for n_, o in (("m_vColorBlend", 0x47), ("m_vNormal", 0x242), ("m_vTarget", 0x31d)):
        v = k[n_]; i32(OBJ + o * 8 + 0x10, v["type"]); put(OBJ + o * 8 + 0x14, v["literal"]); i32(OBJ + o * 8 + 0x6c, v["attr"]); put(OBJ + o * 8 + 0x70, v["scale"])
    lights.clear(); call(DRAW, OBJ, B, CTX, SEED)
    w["cur"] = {a: cur[a] for a in (0, 4, 6, 7, 11, 12, 20, 21)}
    return dict(fields=k, **w, slots=slots, lights=[dict(l) for l in lights])


if __name__ == "__main__":
    a = sys.argv; R.seed(int(a[3]) if len(a) > 3 else 20261223); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 24):
        try: out.append(one())
        except Exception as e: s = f"{e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", sum(len(k["lights"]) for k in out), "lights", err or "")

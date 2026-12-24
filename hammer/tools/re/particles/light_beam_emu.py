"""Run C_OP_RenderLightBeam's draw (particles_20261124.dll 0x1802f4950) in unicorn on fields_emu.py's fake collection, over a few
draws with the same slots, with a query that writes down the lights it is asked for (vf 0x120) and lets go of (vf 0x128). For
web/src/features/particle-render/light-beam.test.ts.

    python light_beam_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES as for attr_emu.py)
"""
from omni2_light_emu import *

DRAW = 0x1802f4950
held, serial = {}, [0]


def make_light(uc):
    d, m, at = uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9), struct.unpack("<Q", uc.mem_read(uc.reg_read(UC_X86_REG_RSP) + 0x28, 8))[0]
    # the handle: a scene object with its attribute block in place, so its attributes are only written to scratch
    held[at] = dict(desc=get(d, 59), kind=uc.mem_read(d + 0xec, 1)[0], transform=get(m, 12)); u64(at, OBJECT)
    uc.reg_write(UC_X86_REG_RAX, OBJECT)


def drop_light(uc):
    pass  # the draw clears the handle itself


OBJECT = X + 0x1_0000
hook_import(Q + 0x10 + 0x120, make_light); hook_import(Q + 0x10 + 0x128, drop_light)
for at in (0x1800126c0, 0x1800128e0, 0x1800124a0): stub(at, lambda uc: None)  # a scene object's attributes by their names' hashes
native_in(DRAW)


def one():
    u.mem_write(Collection.ATTRS, bytes(0x8_0000)); c, at, w = world(); B = c.BASE; n = w["first"] + w["n"]; cur = {}
    spread = R.choice([[90] * 3, [90, 5, 1], [2, 60, 2], [0, 0, 40], [0, 0, 0]])
    step = [uni(-s, s) for s in spread]
    cur[0] = [[uni(-s, s) / 4 + p * d for s, d in zip(spread, step)] for p in range(n)] if R.random() < 0.7 else [[uni(-s, s) for s in spread] for _ in range(n)]
    cur[6] = [R.choice([[1.0] * 3, [uni(0, 1) for _ in range(3)]]) for _ in range(n)]; cur[7] = [R.choice([1.0, uni(0, 1)]) for _ in range(n)]; cur[11] = list(range(n))
    for a in (0, 6, 7, 11): at[a] = c.attr(a, 3 if a in (0, 6) else 1, cur[a])
    i32(at[11], *cur[11])
    i32(B + 0x74, n, (n + 3) // 4); u64(B + 0x1d8, Q); u64(B + 0x3b8, LIGHTS); i32(B + 0x8bc, 0); u64(B + 0x1e0, X + 0xa000); u64(X + 0xa0b8, 1)
    u.mem_write(OBJ, bytes(0x4000)); u64(OBJ, vtable_of("C_OP_RenderLightBeam")); seed_thread(); H.heap[0] = HEAP + 0x60_0000
    u.mem_write(CTX, bytes(0x100)); u.mem_write(SLOTS, bytes(0x2000)); u.mem_write(OBJECT, bytes(0x1000)); u64(OBJECT + 0xa8, OBJECT + 0x200)
    slots = min(R.choice([64, 64, 3]), n); i32(CTX, slots); u64(CTX + 8, SLOTS); put(CTX + 0x20, [1.0] * 4); byte(CTX + 0x34, 1); held.clear()
    pick = lambda o, *v: fix(o, R.choice(v)); draws = []
    for turn in range(R.randint(1, 3)):
        k = dict(m_vColorBlend=vin(0x238, False), m_nColorBlendType=whole(0x910, R.randint(0, 12)), m_flLightStyleTime=pick(0x920, 0.0), m_flBrightnessLumensPerMeter=pick(0xa98, 1000.0, uni(1, 4000), uni(1, 4000), uni(1, 4000), 0.0),
                 m_flNumberOfLightsToCreate=pick(0xc10, 1.0, 1.0, 2.0, 3.0, uni(0, 9), 40.0), m_bCastShadows=flag(0xd88, 0.3), m_bDynamicBounce=flag(0xd89, 0.3), m_flBounceScale=pick(0xd90, 1.0), m_flSkirt=pick(0xf08, 0.1, 1.0, 0.0, uni(0, 1)),
                 m_flRange=pick(0x1080, 512.0, 128.0, uni(20, 600), uni(-20, 600)), m_flThickness=pick(0x11f8, 1.0, uni(0.2, 9), uni(0.2, 9), uni(-1, 9)), m_flInnerConeAngle=pick(0x1370, 180.0, uni(-9, 190), uni(0, 90)),
                 m_flOuterConeAngle=pick(0x14e8, 180.0, uni(-9, 190), uni(0, 90)), m_vecConeRotationOffset=vin(0x1660, False), m_flFogContribution=pick(0x1d40, 0.0, 1.0),
                 m_flRenderFilter=R.choice([lambda: pick(0x1eb8, 1.0), lambda: pick(0x1eb8, 1.0), lambda: pick(0x1eb8, 0.5, 2.0), lambda: fin(0x1eb8)])())
        k["m_vColorBlend"].update(type=0, literal=R.choice([[1.0] * 3, [uni(0, 1) for _ in range(3)]])); k["m_vecConeRotationOffset"].update(type=0, literal=R.choice([[0.0] * 3, r3(180)]))
        for n_, o in (("m_vColorBlend", 0x238), ("m_vecConeRotationOffset", 0x1660)): i32(OBJ + o + 0x10, k[n_]["type"]); put(OBJ + o + 0x14, k[n_]["literal"])
        call(DRAW, OBJ, B, CTX, SEED)
        lit = [[held[SLOTS + s * 0x38 + 8 * h] for h in range(6) if struct.unpack("<Q", u.mem_read(SLOTS + s * 0x38 + 8 * h, 8))[0]] for s in range(slots)]
        draws.append(dict(fields=k, lights=lit)); byte(CTX + 0x34, 1)
    w["cur"] = cur
    return dict(**w, slots=slots, draws=draws)


if __name__ == "__main__":
    a = sys.argv; R.seed(int(a[3]) if len(a) > 3 else 20261224); out, err = [], {}
    for _ in range(int(a[2]) if len(a) > 2 else 24):
        try: out.append(one())
        except Exception as e: s = f"{e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", sum(len(s) for k in out for d in k["draws"] for s in d["lights"]), "lights", err or "")

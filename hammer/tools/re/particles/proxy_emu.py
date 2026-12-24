"""Run the draws of C_OP_RenderMaterialProxy (particles_20261124.dll 0x1802e97d0) and C_OP_RenderScreenShake (0x1802f6ce0) in
unicorn on fields_emu.py's fake collection, a few with the same context (made by the class's own vf 0x58), with a query that
writes down what it is told. For web/src/features/particle-render/material-proxy.test.ts.

    python proxy_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES as for attr_emu.py)
"""
from omni2_light_emu import *

PROXY, PROXY_INIT, SHAKE = 0x1802e97d0, 0x1802e9240, 0x1802f6ce0
told, MATERIAL, VARS, HASHES = [], X + 0xb000, X + 0xb100, X + 0xb300
arg = lambda uc, n: uc.reg_read(UC_X86_REG_RSP) + 8 * n  # the n-th argument at the entry, from 5


def white(uc):
    put(uc.reg_read(UC_X86_REG_RDX), [1.0] * 4); uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RDX))


low = lambda r: u.reg_read(r) & 0xffffffff
slot = lambda o, f: hook_import(Q + 0x10 + o, f)
slot(0x220, lambda uc: told.append(["float", low(UC_X86_REG_R9), get(arg(uc, 5), 1)[0]]))
slot(0x228, lambda uc: told.append(["vec", low(UC_X86_REG_R9), get(struct.unpack("<Q", uc.mem_read(arg(uc, 5), 8))[0], 4)]))
slot(0x230, lambda uc: told.append(["material", int(uc.reg_read(UC_X86_REG_R9) != 0)]))
slot(0x238, lambda uc: told.append(["tint", get(uc.reg_read(UC_X86_REG_R9), 4)]))
slot(0x240, white)
slot(0x180, lambda uc: told.append(["shake", get(uc.reg_read(UC_X86_REG_RDX), 3)])); slot(0x188, lambda uc: told.append(["shake", get(uc.reg_read(UC_X86_REG_RDX), 3)]))
for d in (PROXY, SHAKE): native_in(d)
ONES = [0, 1, 3, 4, 6, 7, 16, 18, 21]


def scene(cls):
    u.mem_write(Collection.ATTRS, bytes(0x8_0000)); c, at, w = world(); B = c.BASE; n = w["first"] + w["n"]
    cur = {a: [[uni(-1, 2) for _ in range(3)] if a in (0, 6, 21) else R.choice([0.0, 1.0, uni(-1, 3)]) for _ in range(n)] for a in ONES}; cur[11] = list(range(n))
    for a in cur: at[a] = c.attr(a, 3 if a in (0, 6, 21) else 1, cur[a])
    i32(at[11], *cur[11]); i32(B + 0x74, n, (n + 3) // 4); u64(B + 0x1d8, Q); i32(B + 0x8bc, 0); byte(B + 0x8c0, 0x80); u64(B + 0x1e0, X + 0xa000); u64(X + 0xa0b8, 1)
    u.mem_write(OBJ, bytes(0x4000)); u64(OBJ, vtable_of(cls)); seed_thread(); H.heap[0] = HEAP + 0x60_0000; u.mem_write(CTX, bytes(0x100)); byte(CTX, 1)
    w["cur"] = cur
    return B, at, w


def mostly_shown(o):
    """A float input whose value a colour byte can show."""
    f = fin(o); f.update(literal=uni(-0.2, 1.2), rmin=uni(-0.2, 1), rmax=uni(0, 1.2)); put(OBJ + o + 0x18, [f["literal"]]); put(OBJ + o + 0x74, [f["rmin"], f["rmax"]])
    return f


def proxy():
    B, _, w = scene("C_OP_RenderMaterialProxy"); call(PROXY_INIT, OBJ, B, CTX); draws = []
    if R.random() < 0.05: w.update(n=0, first=0); i32(B + 0x74, 0, 0)
    has = R.random() < 0.8; u64(MATERIAL, int(has)); u64(OBJ + 0x250, MATERIAL if has or R.random() < 0.5 else 0)
    names = [(R.choice([0, 1, 3, 4, 6, 7]), uni(-2, 2)) for _ in range(R.choice([0, 1, 3]))]
    i32(OBJ + 0x238, len(names)); u64(OBJ + 0x240, VARS); i32(OBJ + 0xc28, len(names)); u64(OBJ + 0xc30, HASHES)
    for j, (a, s) in enumerate(names): i32(VARS + 16 * j + 8, a); put(VARS + 16 * j + 12, [s]); i32(HASHES + 4 * j, 100 + j)
    fixed = dict(m_nMaterialControlPoint=whole(0x230, R.choice([0, 0, 0, 3, -1])), m_nProxyType=whole(0x234, R.choice([0, 0, 1])), m_hOverrideMaterial="m.vmat" if has else "",
                 m_MaterialVars=[dict(m_strVariable=f"$V{j}", m_nVariableField=a, m_flScale=s) for j, (a, s) in enumerate(names)])
    for _ in range(R.randint(1, 4)):
        k = dict(fixed, m_flMaterialOverrideEnabled=fix(0x258, R.choice([1.0, 1.0, 0.0, uni(-1, 1)])) if R.random() < 0.7 else fin(0x258), m_vecColorScale=vin(0x3d0, False), m_flAlpha=R.choice([lambda: fix(0xaa8, uni(-0.2, 1.4)), lambda: mostly_shown(0xaa8), lambda: mostly_shown(0xaa8)])(), m_nColorBlendType=whole(0xc20, R.choice([0, 0, R.randint(0, 12)])))
        if R.random() < 0.6: k["m_vecColorScale"].update(type=0, literal=R.choice([[1.0] * 3, [0.5] * 3, [uni(0, 1.5) for _ in range(3)], [uni(-1, 2) for _ in range(3)]]))
        i32(OBJ + 0x3e0, k["m_vecColorScale"]["type"]); put(OBJ + 0x3e4, k["m_vecColorScale"]["literal"])
        told.clear(); call(PROXY, OBJ, B, CTX, SEED); draws.append(dict(fields=k, told=list(told)))
    return dict(**w, cls="C_OP_RenderMaterialProxy", draws=draws)


def shake():
    B, at, w = scene("C_OP_RenderScreenShake"); n = w["first"] + w["n"]; draws = []
    k = {f: R.choice([1.0, 1.0, uni(-2, 2), 0.0]) for f, o in (("m_flDurationScale", 0x230), ("m_flRadiusScale", 0x234), ("m_flFrequencyScale", 0x238), ("m_flAmplitudeScale", 0x23c))}
    put(OBJ + 0x230, list(k.values()))
    for f, o in (("m_nRadiusField", 0x240), ("m_nDurationField", 0x244), ("m_nFrequencyField", 0x248), ("m_nAmplitudeField", 0x24c)): k[f] = whole(o, R.choice([1, 3, 4, 7, 16]))
    k["m_nFilterCP"] = whole(0x250, R.choice([-1, 0]))
    for _ in range(2):
        byte(CTX, 1); told.clear(); call(SHAKE, OBJ, B, CTX, SEED)
        draws.append(dict(fields=k, told=len(told), scratch=[get(at[18] + 16 * (p // 4) + 4 * (p % 4), 1)[0] for p in range(n)]))
    return dict(**w, cls="C_OP_RenderScreenShake", draws=draws)


def one(cls): return shake() if cls == "shake" else proxy()  # for a coverage run


if __name__ == "__main__":
    a = sys.argv; R.seed(int(a[3]) if len(a) > 3 else 20261224); out, err = [], {}
    for i in range(int(a[2]) if len(a) > 2 else 40):
        try: out.append(shake() if i % 5 == 4 else proxy())
        except Exception as e: s = f"{e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", sum(len(k["draws"]) for k in out), "draws", err or "")

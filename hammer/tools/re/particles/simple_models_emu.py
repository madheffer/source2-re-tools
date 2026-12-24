"""C_OP_RenderSimpleModelCollection's draw 0x1802e7b60: the instances it hands the system manager (vf 0x1b8), for
web/src/features/particle-render/simple-models.test.ts.  python simple_models_emu.py out.json rounds seed"""
from op2_emu import *
from op2_emu import R, F
from unicorn import UC_HOOK_CODE
X = HEAP + 0xc8_0000; CTX, ROOT, HANDLE, VARS, MGR, LISTS, ONCE = (X + 0x8000 * i for i in range(7))
told, box = [], []
u.mem_write(0x18037d450, b"\xc3"); u.hook_add(UC_HOOK_CODE, lambda uc, a, n, d: (put(uc.reg_read(UC_X86_REG_RDX), box[:3]), put(uc.reg_read(UC_X86_REG_R8), box[3:])), begin=0x18037d450, end=0x18037d450)  # the model's bounds
byte(VARS + 0x58, 0); u64(0x18065bbf8, VARS); u64(0x18065bd00, VARS); u64(MGR, MGR + 8); u64(0x180655c60, MGR); u64(HANDLE, ROOT); i32(HANDLE + 0x20, 1)


@lambda f: hook_import(MGR + 8 + 0x1b8, f)
def instances(uc):
    sp = uc.reg_read(UC_X86_REG_RSP); at, n = struct.unpack("<Qi", uc.mem_read(sp + 0x38, 12))
    for i in range(n): told.append([list(get(at + 100 * i, 12)), struct.unpack("<I", uc.mem_read(at + 100 * i + 96, 4))[0]])


def set_at(rows, p, k, v, vec):
    if vec: rows[p][k] = v
    else: rows[p] = v


def one():
    c, w = collection(); B, n = c.BASE, w["n"]; told.clear(); box[:] = [F(R.uniform(-90, 40)) for _ in range(6)]
    given = dict(m_bCenterOffset=R.random() < 0.6, m_fDrawFilter=fin(lo=0, hi=2) if R.random() < 0.6 else lit(R.choice([1.0, 1.0, 0.5, 2.0])), m_bDisableMotionBlur=R.random() < 0.4, m_nAngularVelocityField=R.choice([19, 2, 21]), m_fSizeCullScale=lit(1.0))
    ready("C_OP_RenderSimpleModelCollection", OBJ, given, B); u64(OBJ + 0x238, HANDLE)
    for a in (6, 7, 16):  # colours round about what a byte holds, halves too
        for p in range(n):
            for k in range(3 if a in VEC else 1):
                if R.random() < 0.5: v = F(R.choice([R.uniform(0, 1.2), (R.randint(0, 254) + 0.5) / 255, R.uniform(-2, 0)])); set_at(w["cur"][a], p, k, v, a in VEC); put(AREA + a * STEP + ((p // 4) * 4 * (3 if a in VEC else 1) + k * 4 + p % 4) * 4, [v])
    u.mem_write(CTX, bytes(0x100)); u64(CTX + 0x38, LISTS); i32(CTX + 0x40, 64); u64(CTX + 0x50, LISTS + 0x4000); i32(CTX + 0x58, 64)
    i32(OBJ + 0x4a8, 0x80); i32(CTX + 0x80, 1234)  # the filter's seed, behind the context's own part
    byte(B + 0x8c0, 0x80); u64(B + 0x1e0, ROOT); u64(ROOT + 0xb8, 1); u64(B + 0x1d0, 0); flat = R.random() < 0.3 and given["m_fDrawFilter"].get("m_nScalarAttribute") != 3
    if flat: byte(B + 0x463, 0)
    call(0x1802e7b60, OBJ, B, CTX, 1); drawn = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"]
    return dict({q: w[q] for q in ("n", "time", "dt", "prevDt", "sysSeed", "counter", "earlier", "cps", "c918")}, first=0, cur={a: w["cur"][a] for a in (0, 2, 3, 4, 6, 7, 11, 12, 16, 20, 21)}, f=given, flat=flat, box=list(box), drawn=drawn, told=list(told))


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3])); out = [one() for _ in range(int(a[2]))]
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases")

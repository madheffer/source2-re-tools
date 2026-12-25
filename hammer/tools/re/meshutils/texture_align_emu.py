"""Texture alignment and tool slider floats of hammer.dll 20261112 in unicorn, random cases with the dll's own outputs:
  justify  0x180ae48a0(mode, extremes, size, &U, &V, &scale)     web/src/lib/mesh/texture-align.vectors.json
  rotate   0x180ae4ae0(&params, degrees)                            (same file)
  cylinder 0x180a68fe0 (corner positions given by a hook on 0x180ccaf60)   (same file)
  scale    0x180b1d240(scale, to-world, pivot, &M) and M · point           web/src/features/block/block-gizmo.vectors.json
  snap     0x18032b580(tool, value); width 0x1802d00b0(tool) with +0x1a0 = 2 (grid size 0x180885d30 given by a hook)
                                                                 web/src/features/face-bevel/bevel-slider.vectors.json
python tools/re/meshutils/texture_align_emu.py
"""
import ctypes, json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
import hammer_emu as H  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_R9, UC_X86_REG_RDX, UC_X86_REG_XMM0, UC_X86_REG_XMM1  # noqa: E402

t0 = ctypes.WinDLL(os.path.abspath(os.path.join(H.rn_emu.BIN, "tier0_20261112.dll")))
f32, r = H.f32, random.Random(4890)


def imp(fn, n):
    def h(uc):
        a = [H.bitsf(uc.reg_read(x) & 0xffffffff) for x in (UC_X86_REG_XMM0, UC_X86_REG_XMM1)[:n]]
        uc.reg_write(UC_X86_REG_XMM0, H.fbits(fn(*a)))
        e._ret(uc)
    return h


def native(name, n):
    fn = getattr(t0, name)
    fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float] * n
    return imp(fn, n)


e = H.HammerEmu(extra={b"V_atan2f": native("V_atan2f", 2), b"V_fmodf": native("V_fmodf", 2), b"V_powf": native("V_powf", 2),
                       b"V_log2f": native("V_log2f", 1), b"V_roundf": native("V_roundf", 1),
                       b"floorf": imp(lambda x: float(math.floor(x)), 1)})
base, pos, grid = e.brk, [], [1.0]


def position(uc, *_):  # 0x180ccaf60(mesh, &corner handle, transform, &out)
    i = struct.unpack("<I", uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 4))[0]
    uc.mem_write(uc.reg_read(UC_X86_REG_R9), struct.pack("<3f", *pos[i]))
    e._ret(uc)


def ret(get):
    def h(uc, *_):
        uc.reg_write(UC_X86_REG_XMM0, H.fbits(get()))
        e._ret(uc)
    return h


for a, h in ((0x180ccaf60, position), (0x18097c320, ret(lambda: 0.125)), (0x180885d30, ret(lambda: grid[0]))):
    e.u.hook_add(UC_HOOK_CODE, h, begin=a, end=a)


def words(p, n):
    return list(struct.unpack("<%dI" % n, e.read(p, n * 4)))


def rnd3(s):
    return [f32(r.uniform(-s, s)) for _ in range(3)]


def unit():
    v = rnd3(1)
    l = sum(x * x for x in v) ** 0.5
    return [f32(x / l) for x in v]


def xmm0():
    return H.fbits(H.bitsf(e.u.reg_read(UC_X86_REG_XMM0) & 0xffffffff))


justify, cyl, scale, snap, width = [], [], [], [], []
for k in range(72):
    e.brk = base
    ext, size = [rnd3(900) for _ in range(6)], [float(r.choice([64, 512, 1024])), float(r.choice([128, 300, 2048]))]
    U, V, sc = unit() + [f32(r.uniform(0, 99))], unit() + [f32(r.uniform(0, 99))], [f32(r.choice([.125, .1, .37, 0.])), f32(r.choice([.125, .25, .0371]))]
    q = [e.putf(*v) for v in (sum(ext, []), size, U, V, sc)]
    e.call(0x180ae48a0, [k % 9, q[0], q[1], q[2]], [q[3], q[4]])
    justify.append([k % 9, ext, size, U, V, sc, words(q[2], 4) + words(q[3], 4) + words(q[4], 2)])
for k in range(24):
    e.brk = base
    counts = [r.randint(3, 5) for _ in range(r.randint(1, 3))]
    pos[:] = [rnd3(500) for _ in range(sum(counts))]
    if k % 3 == 0:
        pos[:] = [[f32(abs(p[0]) + 900), p[1], p[2]] for p in pos]
    n, face = len(pos), sum([[i] * c for i, c in enumerate(counts)], [])
    this = e.put(bytearray(struct.pack("<QffII", 0, 1.0, 1.0, k & 1, 0)))
    size = [float(r.choice([64, 512])), float(r.choice([300, 2048]))]
    h = e.put(bytearray(b"".join(struct.pack("<4I", i, 0, 0, 0) for i in range(n))))
    fi, out = e.put(bytearray(struct.pack("<%di" % n, *face))), e.put(bytearray(n * 8))
    e.call(0x180a68fe0, [this, 0, 0, e.putf(*size)], [len(counts), n, h, fi, out])
    cyl.append([k & 1, size, counts, list(pos), words(out, n * 2)])
for k in range(40):
    e.brk = base
    x = unit()
    y = unit()
    d = sum(a * b for a, b in zip(x, y))
    y = [b - d * a for a, b in zip(x, y)]
    l = sum(a * a for a in y) ** 0.5
    y = [f32(a / l) for a in y]
    z = [f32(x[1] * y[2] - x[2] * y[1]), f32(x[2] * y[0] - x[0] * y[2]), f32(x[0] * y[1] - x[1] * y[0])]
    o, piv, S, v = rnd3(2000), rnd3(2000), [f32(r.uniform(-3, 3)) for _ in range(3)], rnd3(300)
    M, res = e.put(bytearray(64)), e.put(bytearray(16))
    world = e.putf(*[c for i in range(3) for c in (x[i], y[i], z[i], o[i])])
    e.call(0x180b1d240, [e.putf(*S), world, e.putf(*piv), M], [])
    m = [H.bitsf(w) for w in words(M, 12)]
    scale.append([x, y, z, o, piv, S, v, [H.fbits(f32(f32(m[4 * i + 3]) + f32(m[4 * i + i] * v[i]))) for i in range(3)]])
for k in range(60):
    e.brk = base
    grid[0] = float(r.choice([1, 4, 8, 64, .5]))
    doc = e.put(bytearray(0x200))
    tool = e.put(bytearray(0x200))
    e.u.mem_write(tool + 0xf0, struct.pack("<Q", doc))
    e.u.mem_write(doc + 0x138, struct.pack("<Q", doc))
    v, w = f32(r.uniform(-1, 1) * r.choice([.3, 5, 300])), f32(r.uniform(0, 1) * r.choice([1, 40, 3000]))
    e.u.reg_write(UC_X86_REG_XMM1, H.fbits(v))
    e.call(0x18032b580, [tool, 0, 0, 0], [])
    snap.append([v, grid[0], xmm0()])
    e.u.mem_write(tool + 0x138, struct.pack("<f", w))
    e.u.mem_write(tool + 0x1a0, struct.pack("<I", 2))  # the width
    e.call(0x1802d00b0, [tool, 0, 0, 0], [])
    width.append([w, grid[0], xmm0()])

rotate = []
for k in range(60):
    e.brk = base
    U, V, deg = unit() + [f32(r.uniform(0, 512))], unit() + [f32(r.uniform(0, 512))], f32(r.choice([90, -90, 15, 180, r.uniform(-400, 400)]))
    if k % 12 == 5:
        V[:3] = [-c for c in U[:3]]
    p = e.putf(*U, *V, .25, .25)
    e.u.reg_write(UC_X86_REG_XMM1, H.fbits(deg))
    e.call(0x180ae4ae0, [p, 0, 0, 0], [])
    rotate.append([U, V, deg, words(p, 8)])


def write(name, d):
    with open(os.path.join(HERE, "..", "..", "..", "web", "src", *name.split("/")), "w", newline="\n") as fh:
        fh.write("{\n" + ",\n".join('"%s":[\n%s\n]' % (k, ",\n".join(json.dumps(c, separators=(",", ":")) for c in v)) for k, v in d.items()) + "\n}\n")


write("lib/mesh/texture-align.vectors.json", dict(justify=justify, cylinder=cyl, rotate=rotate))
write("features/block/block-gizmo.vectors.json", dict(scale=scale))
write("features/face-bevel/bevel-slider.vectors.json", dict(snap=snap, width=width))
print(len(justify), len(cyl), len(scale), len(snap))

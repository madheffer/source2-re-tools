"""Mesh float functions of hammer.dll 20261112 in unicorn, random cases with the dll's own outputs (float32 bits):
  wrap    0x180ae5020(planeA, planeB, &U, &V, &scale)       web/src/lib/mesh/wrap-face-textures.vectors.json
  lines   0x180bf6800(p0, p1, q0, q1, &a, &b, &s, &t)       (same file)
  frames  0x180371340(-, n, points, closed, &A, &B)         web/src/lib/mesh/extrude-along-edges.vectors.json
  profile 0x180371ff0 (Absolute) and 0x180372b20 (Object Local), their loop positions given by a hook (same file)

python tools/re/meshutils/mesh_float_emu.py
"""
import ctypes, json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
import hammer_emu as H  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RDX, UC_X86_REG_XMM0  # noqa: E402

t0 = ctypes.WinDLL(os.path.abspath(os.path.join(H.rn_emu.BIN, "tier0_20261112.dll")))
t0.V_acosf.restype, t0.V_acosf.argtypes = ctypes.c_float, [ctypes.c_float]
t0.V_acosd.restype, t0.V_acosd.argtypes = ctypes.c_double, [ctypes.c_double]
f32, r = H.f32, random.Random(5020)


def acosf(uc):
    uc.reg_write(UC_X86_REG_XMM0, H.fbits(t0.V_acosf(H.bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff))))
    e._ret(uc)


def acosd(uc):
    x = struct.unpack("<d", struct.pack("<Q", uc.reg_read(UC_X86_REG_XMM0) & (2**64 - 1)))[0]
    uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<Q", struct.pack("<d", t0.V_acosd(x)))[0])
    e._ret(uc)


e = H.HammerEmu(extra={b"V_acosf": acosf, b"V_acosd": acosd})
base_heap = e.brk
loop = []


def positions(uc, *_):  # 0x180917f90 / 0x180916ac0(loop, &positions): the vector points at our memory, not owned
    v = uc.reg_read(UC_X86_REG_RDX)
    uc.mem_write(v, struct.pack("<iiQii", len(loop), 0, loop_ptr, len(loop), -0x40000000))
    e._ret(uc)


for a in (0x180917f90, 0x180916ac0):
    e.u.hook_add(UC_HOOK_CODE, positions, begin=a, end=a)
e.u.hook_add(UC_HOOK_CODE, lambda uc, *_: e._ret(uc), begin=0x180072ca0, end=0x180072ca0)  # the vectors have room


def words(p, n):
    return list(struct.unpack("<%dI" % n, e.read(p, n * 4)))


def vec(room):
    data = e.put(bytearray(room))
    return e.put(bytearray(struct.pack("<iiQii", 0, 0, data, 1 << 20, 0))), data


def rnd3(s, grid=False):
    return [float(round(r.uniform(-s, s) / 16) * 16) if grid else f32(r.uniform(-s, s)) for _ in range(3)]


def unit():
    v = rnd3(1)
    l = sum(x * x for x in v) ** 0.5
    return [f32(x / l) for x in v] if r.random() < .8 else r.choice([[0., 0., 1.], [1., 0., 0.], [0., -1., 0.]])


wrap, lines, frames, profile = [], [], [], []
for k in range(120):
    e.brk = base_heap
    a, b = unit() + [f32(r.uniform(-4000, 4000))], unit() + [f32(r.uniform(-4000, 4000))]
    if k % 15 == 0:
        b = list(a)
    U, V = unit() + [f32(r.uniform(0, 512))], unit() + [f32(r.uniform(0, 512))]
    sc = [f32(r.choice([.125, .25, .1, .0371])), f32(r.choice([.125, .25, .1, -.5]))]
    if k % 20 == 7:
        sc[k % 2] = 0.0
    q = [e.putf(*v) for v in (a, b, U, V, sc)]
    e.call(0x180ae5020, q[:4], [q[4], 0, e.put(bytearray(32))])
    wrap.append([a, b, U, V, sc, words(q[2], 4) + words(q[3], 4) + words(q[4], 2)])
for k in range(120):
    e.brk = base_heap
    s, g = r.choice([8, 300, 9000]), k % 3 == 0
    p0, p1, q0 = rnd3(s, g), rnd3(s, g), rnd3(s, g)
    q1 = rnd3(s, g) if k % 4 else [f32(x + (y - z) * 2) for x, y, z in zip(q0, p1, p0)]
    if k % 11 == 5:
        q1 = list(q0)
    if k % 13 == 5:
        p1 = list(p0)
    q, o = [e.putf(*v) for v in (p0, p1, q0, q1)], e.put(bytearray(64))
    ok = e.call(0x180bf6800, q, [o, o + 16, o + 32, o + 36]) & 1
    lines.append([p0, p1, q0, q1, ok, words(o, 3) + words(o + 16, 3)])
for k in range(48):
    e.brk = base_heap
    n, s, closed = r.randint(2, 6), r.choice([40, 900]), k % 3 == 2
    pts = [rnd3(s, k % 4 == 0) for _ in range(n)]
    if k % 5 == 1:
        pts = [[0.0, 0.0, float(64 * i)] for i in range(n)]
    P, (va, da), (vb, db) = e.putf(*sum(pts, [])), vec(n * 48), vec(n * 48)
    e.call(0x180371340, [0, n, P, int(closed)], [va, vb])
    frames.append([pts, int(closed), words(da, n * 12), words(db, n * 12)])
    loop = [rnd3(s, k % 4 == 1) for _ in range(r.randint(3, 9))]
    loop_ptr = e.putf(*sum(loop, []))
    path = e.put(bytearray(struct.pack("<iiQii", n, 0, P, n, 0)))
    out, do = vec(len(loop) * 12)
    fl = e.call(0x180371ff0, [path, vb, n if closed else n - 1, 0], [out]) & 1
    out2, do2 = vec(len(loop) * 12)
    fl2 = e.call(0x180372b20, [0, out2]) & 1
    profile.append([loop, fl, words(do, len(loop) * 3), fl2, words(do2, len(loop) * 3)])


def write(name, d):
    with open(os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "mesh", name), "w", newline="\n") as fh:
        fh.write("{\n" + ",\n".join('"%s":[\n%s\n]' % (k, ",\n".join(json.dumps(c, separators=(",", ":")) for c in v)) for k, v in d.items()) + "\n}\n")


write("wrap-face-textures.vectors.json", dict(wrap=wrap, lines=lines))
write("extrude-along-edges.vectors.json", dict(frames=frames, profile=profile))
print(len(wrap), len(lines), sum(c[4] for c in lines), len(frames))

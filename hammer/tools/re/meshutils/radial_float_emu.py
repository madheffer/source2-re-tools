"""Radial Align's loop function 0x1809b6350(mesh, verts, frame) of hammer.dll 20261112 in unicorn on random loops, with
0x180ccb060 (a vertex position) and 0x180cdcbf0 (SetVertexPositions) replaced: writes
web/src/lib/mesh/radial-align.vectors.json (float32 bits of the new positions).

python tools/re/meshutils/radial_float_emu.py
"""
import ctypes, json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
import hammer_emu as H  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_XMM0  # noqa: E402

f32, r = H.f32, random.Random(6350)
t0 = ctypes.WinDLL(os.path.abspath(os.path.join(H.rn_emu.BIN, "tier0_20261112.dll")))
t0.V_acosf.restype, t0.V_acosf.argtypes = ctypes.c_float, [ctypes.c_float]


def acosf(uc):
    uc.reg_write(UC_X86_REG_XMM0, H.fbits(t0.V_acosf(H.bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff))))
    e._ret(uc)


e = H.HammerEmu(extra={b"V_acosf": acosf})
pts, got = [], []


def ret(uc, v=0):
    uc.reg_write(UC_X86_REG_RAX, v)
    e._ret(uc)


def grow(uc, addr, size, data):
    """0x18009f860(vec, extra): CUtlVector<Vector> growth."""
    v, k = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX) & 0xffffffff
    p = e.put(bytearray(12 * (k + 4)))
    uc.mem_write(v + 8, struct.pack("<QI", p, k))
    ret(uc)


def position(uc, addr, size, data):
    h, out = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R9)
    uc.mem_write(out, struct.pack("<3f", *pts[struct.unpack("<I", uc.mem_read(h, 4))[0]]))
    ret(uc)


def write(uc, addr, size, data):
    v = uc.reg_read(UC_X86_REG_R9)
    n, _, p = struct.unpack("<iiQ", uc.mem_read(v, 16))
    got[:] = struct.unpack("<%dI" % (3 * n), uc.mem_read(p, 12 * n))
    uc.mem_write(v + 8, bytes(16))
    ret(uc)


for a, fn in ((0x18009f860, grow), (0x180ccb060, position), (0x180cdcbf0, write)):
    e.u.hook_add(UC_HOOK_CODE, fn, begin=a, end=a)
e.u.mem_write(0x181593210, b"\xc3")  # __chkstk: the emulated stack is mapped whole
heap, cases = e.brk, []


def unit():
    v = [r.gauss(0, 1) for _ in range(3)]
    l = math.sqrt(sum(x * x for x in v))
    return [x / l for x in v]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


for k in range(80):
    e.brk = heap
    x, y = [1., 0., 0.], [0., 1., 0.]
    if k % 4:
        x = unit()
        y = cross(x, unit())
        l = math.sqrt(sum(t * t for t in y))
        y = [t / l for t in y]
    n, s, c = r.randint(3, 12), r.choice([8, 64, 900]), [r.uniform(-300, 300) for _ in range(3)]
    ring = []
    for i in range(n):
        a, q = (i + r.uniform(-.35, .35)) / n * 2 * math.pi, s * r.uniform(.6, 1.2)
        ring.append((q * math.cos(a), q * math.sin(a), r.uniform(-.1, .1) * s))
    if k % 4 == 0:
        ring, c = [(round(u / 4) * 4., round(v / 4) * 4., 0.) for u, v, _ in ring], [round(t) * 1. for t in c]
    if k % 5 == 0:  # a point in the middle of a side: no corner there
        ring.insert(1, tuple((a + b) / 2 for a, b in zip(ring[0], ring[1])))
    z = cross(x, y)
    pts = [[f32(c[i] + u * x[i] + v * y[i] + w * z[i]) for i in range(3)] for u, v, w in ring]
    fx = [1., 0., 0.] if k % 3 else [f32(t) for t in unit()]
    fy = [0., 1., 0.] if k % 3 else [f32(t) for t in unit()]
    fz = [0., 0., 1.] if k % 3 else [f32(t) for t in unit()]
    handles = e.put(b"".join(struct.pack("<IIII", i, 0, 0, 0) for i in range(len(pts))))
    verts = e.put(struct.pack("<iiQQ", len(pts), 0, handles, 0))
    e.call(0x1809b6350, [e.put(bytearray(64)), verts, e.putf(*sum(([a, b, d, 0.] for a, b, d in zip(fx, fy, fz)), []))])
    cases.append([pts, [fx, fy, fz], list(got)])
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "mesh", "radial-align.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in cases) + "\n]\n")
print(len(cases))

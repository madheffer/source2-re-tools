"""Polygon clip, work plane and grid crossing functions of hammer.dll 20261112 in unicorn, random cases with the dll's own
outputs (float32 bits), written to web/src/lib/mesh/polygon-clip.vectors.json:
  clip    0x180d1c750(poly, pts, 0, 0, 0, n), 0x180d1eb70(poly, start, end, &out, 0)
  pierce  0x180d22fe0(poly, a, b, &out)
  meet    0x180c010b0(p1, p2, p3, &out)
  plane   0x180924ce0(wp, origin, x, y), then 0x180925290, 0x1809251c0 and 0x180925000 (snap to grid) on one point
  grid    0x1808aedc0(&g, a, b, &out)

python tools/re/meshutils/clip_float_emu.py
"""
import json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
import hammer_emu as H  # noqa: E402
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX  # noqa: E402

f32, r = H.f32, random.Random(1590)
sizes = {}


def new(n, old=0, size=0):
    p = e.malloc(max(n, 16))
    e.u.mem_write(p, bytes(max(n, 16)))
    if old and size:
        e.u.mem_write(p, bytes(e.u.mem_read(old, min(size, n))))
    sizes[p] = n
    return p


def ret(uc, v):
    uc.reg_write(UC_X86_REG_RAX, v)
    e._ret(uc)


def reg(uc, k):
    return uc.reg_read(k)


extra = {
    b"UtlVectorMemory_Alloc": lambda uc: ret(uc, new(reg(uc, UC_X86_REG_R8), reg(uc, UC_X86_REG_RCX), reg(uc, UC_X86_REG_R9))),
    b"UtlVectorMemory_CalcNewAllocationCount": lambda uc: ret(uc, max(reg(uc, UC_X86_REG_R8) & 0xffffffff, (reg(uc, UC_X86_REG_RCX) & 0xffffffff) * 2, 4)),
    b"CMemAllocSystemInitialize": lambda uc: ret(uc, 0),
}
e = H.HammerEmu(extra=extra)
obj, vt, cell = e.malloc(16), e.malloc(512), e.malloc(8)
e.u.mem_write(cell, struct.pack("<Q", obj))
e.u.mem_write(obj, struct.pack("<Q", vt))
vf = {1: lambda uc: ret(uc, new(reg(uc, UC_X86_REG_RDX))), 3: lambda uc: ret(uc, 0),
      2: lambda uc: ret(uc, new(reg(uc, UC_X86_REG_R8), reg(uc, UC_X86_REG_RDX), sizes.get(reg(uc, UC_X86_REG_RDX), 0)))}
for k in range(64):
    e.u.mem_write(vt + 8 * k, struct.pack("<Q", e._stub(vf.get(k) or e._unhandled("IMemAlloc vf %d" % k))))
for d in e.pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports:
        if i.name == b"g_pMemAlloc":
            e.u.mem_write(i.address, struct.pack("<Q", cell))
e.u.mem_write(0x181593210, b"\xc3")  # __chkstk: the emulated stack is mapped whole
base_heap = e.brk


def words(p, n):
    return list(struct.unpack("<%dI" % n, e.read(p, n * 4)))


def unit():
    v = [r.gauss(0, 1) for _ in range(3)]
    l = math.sqrt(sum(x * x for x in v))
    return [x / l for x in v]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def frame(k):
    if k % 3 == 0:
        return [1., 0., 0.], [0., 1., 0.]
    x = unit()
    y = cross(x, unit())
    l = math.sqrt(sum(t * t for t in y))
    return x, [t / l for t in y]


def polygon(k):
    """A star-shaped loop (concave when the radii vary), on the grid for k % 3 == 0; its frame and centre."""
    x, y = frame(k)
    n, s, c = r.randint(3, 9), r.choice([24, 200, 3000]), [r.uniform(-500, 500) for _ in range(3)]
    flat = r.random() < .4
    at = []
    for i in range(n):
        a, q = (i + r.uniform(-.3, .3)) / n * 2 * math.pi, s if flat else s * r.uniform(.25, 1)
        at.append((q * math.cos(a), q * math.sin(a)))
    if k % 3 == 0:
        at, c = [(round(u / 8) * 8., round(v / 8) * 8.) for u, v in at], [round(t / 16) * 16. for t in c]
    return [[f32(c[i] + u * x[i] + v * y[i]) for i in range(3)] for u, v in at], x, y, c, s


def poly(pts):
    P = e.put(bytearray(0x1000))
    e.call(0x180d1c750, [P, e.putf(*sum(pts, [])), 0, 0], [0, len(pts)])
    return P


clip, pierce, meet, plane, grid = [], [], [], [], []
for k in range(240):
    e.brk = base_heap
    pts, x, y, c, s = polygon(k)
    P, n = poly(pts), len(pts)
    i = r.randrange(n)
    j = (i + 1) % n
    mid = [f32(f32(a + b) * .5) for a, b in zip(pts[i], pts[j])]
    u, v = r.uniform(-1.5, 1.5) * s, r.uniform(-1.5, 1.5) * s
    far = [f32(c[t] + u * x[t] + v * y[t]) for t in range(3)]
    a, b = {0: (mid, far), 1: (pts[i], pts[(i + r.randrange(1, n)) % n]), 2: (mid, pts[(i + 2) % n])}.get(k % 4, (far, mid))
    if k % 8 == 3:
        a = [f32(2 * p - q) for p, q in zip(c, far)]
    V = e.put(bytearray(struct.pack("<iiQii", 0, 0, 0, 0, 0)))
    e.call(0x180d1eb70, [P, e.putf(*a), e.putf(*b), V], [0])
    m, _, D = struct.unpack("<iiQ", e.read(V, 16))
    clip.append([pts, a, b, words(D, m * 3) if m else []])
    z = cross(x, y)
    h = r.uniform(-40, 40)
    q = [f32(c[t] + r.uniform(-.6, .6) * s * x[t] + r.uniform(-.6, .6) * s * y[t]) for t in range(3)]
    a, b = [f32(q[t] + h * z[t]) for t in range(3)], [f32(q[t] - r.uniform(1, 40) * z[t] + r.uniform(-9, 9) * x[t]) for t in range(3)]
    o = e.put(bytearray(16))
    ok = e.call(0x180d22fe0, [P, e.putf(*a), e.putf(*b), o]) & 1
    pierce.append([pts, a, b, words(o, 3) if ok else None])
for k in range(80):
    e.brk = base_heap
    p = [[f32(t) for t in unit()] + [f32(r.uniform(-4000, 4000))] for _ in range(3)]
    if k % 10 == 0:
        p[2] = list(p[k // 10 % 2])
    if k % 10 == 1:
        p[1], p[2] = [1., 0., 0., 64.], [0., 0., 1., f32(r.uniform(-90, 90))]
    o = e.put(bytearray(16))
    ok = e.call(0x180c010b0, [e.putf(*t) for t in p] + [o]) & 1
    meet.append([*p, words(o, 3) if ok else None])
for k in range(80):
    e.brk = base_heap
    x, y = ([f32(t) for t in a] for a in frame(k))
    o, p, g = [f32(r.uniform(-900, 900)) for _ in range(3)], [f32(r.uniform(-2000, 2000)) for _ in range(3)], r.choice([.125, 1., 8., 64.])
    W, a, b, q = e.put(bytearray(0x100)), e.put(bytearray(16)), e.put(bytearray(16)), e.putf(*p)
    e.call(0x180924ce0, [W, e.putf(*o), e.putf(*x), e.putf(*y)])
    e.call(0x180925290, [W, a, q])
    e.call(0x1809251c0, [W, b, a])
    e.call(0x180925000, [W, q], xmm={2: g})
    plane.append([o, x, y, p, g, words(a, 3), words(b, 3), words(q, 3), words(W + 0xa4, 4)])
for k in range(80):
    e.brk = base_heap
    g = r.choice([.125, 1., 8., 64., 512.])
    a = [f32(r.uniform(-900, 900)) if r.random() < .8 else g * r.randint(-3, 3) for _ in range(3)]
    b = [t if r.random() < .2 else f32(t + r.uniform(-1, 1) * g * r.choice([.4, 3, 40])) for t in a]
    o = e.put(bytearray(16))
    ok = e.call(0x1808aedc0, [e.putf(g), e.putf(*a), e.putf(*b), o]) & 1
    grid.append([g, a, b, words(o, 3) if ok else None])

with open(os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "mesh", "polygon-clip.vectors.json"), "w", newline="\n") as fh:
    fh.write("{\n" + ",\n".join('"%s":[\n%s\n]' % (k, ",\n".join(json.dumps(c, separators=(",", ":")) for c in v))
                                for k, v in dict(clip=clip, pierce=pierce, meet=meet, plane=plane, grid=grid).items()) + "\n}\n")
print(len(clip), sum(len(c[3]) // 6 for c in clip), sum(c[3] is not None for c in pierce), sum(c[3] is not None for c in grid))

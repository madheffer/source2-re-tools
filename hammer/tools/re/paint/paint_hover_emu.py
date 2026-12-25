"""What the Paint tool's hover tests with, hammer.dll 20261112 in unicorn, for web/src/lib/geometry/segment-box.ts,
web/src/features/paint/target-boxes.ts and paintbrush.ts:
- box: Trace Against Bounding Box' 0x18034d950 (0x180939810, 0x180939230) on a node with the case's box and matrix;
- corner: 0x1803a0390; sphere: 0x180bfe810;
- gather: 0x1801945f0 on a target whose positions, normals and values are filled in.

python tools/re/paint/paint_hover_emu.py   (writes web/src/features/paint/hover.vectors.json; floats as float32 bits)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import R, e, fresh, method, u  # noqa: E402
from hammer_emu import f32  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_RAX, UC_X86_REG_RDX  # noqa: E402

r = random.Random(43)
pick = lambda a, b: f32(r.uniform(a, b))
F = lambda v: struct.pack("<%df" % len(v), *v)
bits = lambda p, n: list(struct.unpack("<%dI" % n, e.read(p, 4 * n)))
unit = lambda: (lambda v: [f32(c / max(1e-9, sum(x * x for x in v) ** 0.5)) for c in v])([r.gauss(0, 1) for _ in range(3)])
W = {}


def local_box(uc, *_):
    uc.mem_write(R(uc, UC_X86_REG_RDX), F(W["min"]))
    uc.mem_write(R(uc, UC_X86_REG_R8), F(W["max"]))
    e._ret(uc)


u.hook_add(UC_HOOK_CODE, local_box, begin=0x180864DF0, end=0x180864DF0)
MATRIX = method(lambda uc: uc.mem_write(R(uc, UC_X86_REG_RDX), W["m"]) or R(uc, UC_X86_REG_RDX))
STREAM = method(lambda uc: 0x7777)  # vf 0x68: the stream's data, the pointer the target kept


def some_box():
    lo = [pick(-300, 300) for _ in range(3)]
    return lo, [f32(x + r.uniform(0.5, 200)) for x in lo]


def box(k):
    fresh()
    lo, hi = some_box()
    ang, o = [pick(-180, 180) for _ in range(3)], [pick(-2000, 2000) for _ in range(3)]
    if k % 4 == 0: ang = [0.0, 0.0, 0.0]
    t = e.put(bytes(64))
    e.call(0x180BF51F0, [e.putf(*ang), e.putf(*o), t])
    W.update(min=lo, max=hi, m=e.read(t, 48))
    m = struct.unpack("<12f", W["m"])
    world = lambda p: [f32(sum(m[4 * i + j] * p[j] for j in range(3)) + m[4 * i + 3]) for i in range(3)]
    at = [r.uniform(lo[i] - 20, hi[i] + 20) for i in range(3)]
    d = unit()
    a, b = world([at[i] - 900 * d[i] for i in range(3)]), world([at[i] + 4000 * d[i] for i in range(3)])
    if k == 5: a = world(at)
    node = e.put(struct.pack("<Q", e.put(struct.pack("<21Q", *([0] * 20 + [MATRIX])))) + bytes(0x100))
    pos, nrm = e.put(bytes(16)), e.put(bytes(16))
    e.call(0x18034D950, [node, e.putf(*a), e.putf(*b), pos], [nrm])
    dist = e.xmm0f()
    c = dict(min=lo, max=hi, m=list(m), a=a, b=b, t=struct.unpack("<I", F([dist]))[0])
    if dist >= 0: c.update(pos=bits(pos, 3), nrm=bits(nrm, 3))
    return c


def corner(k):
    fresh()
    lo, hi = some_box()
    p = [pick(lo[i] - 100, hi[i] + 100) for i in range(3)]
    if k == 0: p = [f32((lo[i] + hi[i]) / 2) for i in range(3)]
    q = e.put(bytes(16))
    e.call(0x1803A0390, [q, e.putf(*p), e.putf(*lo), e.putf(*hi)])
    return dict(min=lo, max=hi, p=p, out=bits(q, 3))


def sphere(k):
    fresh()
    lo, hi = some_box()
    p = [pick(lo[i] - 60, hi[i] + 60) for i in range(3)]
    d = sum(max(lo[i] - p[i], 0, p[i] - hi[i]) ** 2 for i in range(3)) ** 0.5
    # radii at the distance itself, where the order of the float sums decides
    rad = f32(d * (1 + r.choice([-1, 0, 0, 1]) * 2 ** -24)) if k else 0.0
    e.call(0x180BFE810, [e.putf(*lo), e.putf(*hi), e.putf(*p)], xmm={3: rad})
    return dict(min=lo, max=hi, p=p, R=rad, out=u.reg_read(UC_X86_REG_RAX) & 1)


def vec(data, n):
    return struct.pack("<IIQII", n, 0, e.put(data or bytes(16)), n, 0)


def gather(k):
    fresh()
    n, hit, nrm = 40, [pick(-500, 500) for _ in range(3)], unit()
    R0 = f32(max(48.0, f32(pick(4, 80) * 1.5)))
    pos = []
    for _ in range(n):  # half of them on the sphere, to the last bit
        d, s = unit(), R0 if r.random() < 0.5 else r.uniform(0, 1.6 * R0)
        pos.append([f32(hit[i] + s * d[i]) for i in range(3)])
    ns = [unit() for _ in range(n)]
    vals = [[f32(i), 0.0, 0.0, 0.0] for i in range(n)]
    back = k % 3 == 2
    s = 1
    t = bytearray(0x200)
    struct.pack_into("<Q", t, 0, e.put(struct.pack("<16Q", *([0] * 13 + [STREAM, 0, 0]))))
    t[0x88:0x88 + 24] = vec(F([x for p in pos for x in p]), n)
    t[0xA0:0xA0 + 24] = vec(F([x for p in ns for x in p]), n)
    t[0xB8 + 24 * s:0xB8 + 24 * s + 24] = vec(F([x for v in vals for x in v]), n)
    struct.pack_into("<Q", t, 0x148 + 8 * s, 0x7777)
    outs = [e.put(struct.pack("<IIQII", 0, 0, e.put(bytes(16 * n)), n, 0)) for _ in range(3)]
    probe = F(hit + nrm + [R0, f32(R0 * R0)]) + bytes([1 if back else 0]) + bytes(15)
    e.call(0x1801945F0, [e.put(bytes(t)), e.put(probe), s, outs[0]], [outs[1], outs[2]])
    cnt, ptr = struct.unpack("<IIQ", e.read(outs[0], 16))[::2]
    return dict(hit=hit, normal=nrm, R2=f32(R0 * R0), backface=back, pos=pos, nrm=ns, out=[int(e.readf(ptr + 16 * i, 1)[0]) for i in range(cnt)])


out = dict(box=[box(k) for k in range(40)], corner=[corner(k) for k in range(20)], sphere=[sphere(k) for k in range(60)], gather=[gather(k) for k in range(9)])
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "paint", "hover.vectors.json"), "w", newline="\n") as fh:
    fh.write("{\n" + ",\n".join('"%s": [\n%s\n]' % (k, ",\n".join(json.dumps(c, separators=(",", ":")) for c in v)) for k, v in out.items()) + "\n}\n")
print({k: len(v) for k, v in out.items()}, sum("pos" in c for c in out["box"]), "box hits", sum(c["out"] for c in out["sphere"]), "in", [len(c["out"]) for c in out["gather"]])

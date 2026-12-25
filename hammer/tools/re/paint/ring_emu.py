"""The Displacement tool's hover and ring, hammer.dll 20261112 in unicorn, for web/src/features/displacement/disp-ring.ts,
disp-hover.ts and web/src/lib/mesh/sculpt-brush.ts:
- ring: 0x1802ec2c0 with 0x1801878e0 replaced by the case's fractions;
- normal: 0x180186c60 with the gather 0x18018b750, the level 0x180d03b60 (0), the face normal 0x180cc2c40 and the corner
  cache 0x180aa0870 replaced by the case's data;
- move: 0x1802eb460 for ops 10 and 11 on a camera made as in view_camera_emu.py, with the pick 0x1802eb040 replaced;
- leaf: 0x181397a90 records traced by 0x18138dc20 through a one-leaf tree, four rays at once.

python tools/re/paint/ring_emu.py   (writes web/src/features/displacement/disp-ring.vectors.json; floats as float32 bits)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import R, e, fresh, imp, method, skip, u  # noqa: E402
from hammer_emu import f32  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP  # noqa: E402

for d in e.pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports:
        if i.name == b"g_flToolsDefaultFarZ":
            FARZ = i.address
        if i.name == b"V_qsort":  # each ray's hits by distance: leaf() reads them all
            imp(i.address, lambda uc: 0)
e.img = e.read(e.base, len(e.img))
r = random.Random(41)
pick = lambda a, b: f32(r.uniform(a, b))
bits = lambda p, n: list(struct.unpack("<%dI" % n, e.read(p, 4 * n)))
q = lambda uc, a: struct.unpack("<Q", uc.mem_read(a, 8))[0]
slot = lambda uc, k: q(uc, uc.reg_read(UC_X86_REG_RSP) + 8 * k)  # argument k (1-based) at the entry
unit = lambda: (lambda v: [f32(c / max(1e-9, sum(x * x for x in v) ** 0.5)) for c in v])([r.gauss(0, 1) for _ in range(3)])
W = {}
F = lambda v: struct.pack("<%df" % len(v), *v)


def mock(addr, fn):
    def h(uc, *_):
        uc.reg_write(UC_X86_REG_RAX, fn(uc) or 0)
        e._ret(uc)
    u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)


skip(0x180925380, 0x1809253A0, 0x1814A7130, 0x180AA0770)
mock(0x180925520, lambda uc: W.get("valid", 0))
mock(0x1808F7CD0, lambda uc: 0x1234)
mock(0x1801878E0, lambda uc: uc.mem_write(slot(uc, 5), F(W["frac"])))
mock(0x180D03B60, lambda uc: 0)
mock(0x180CC2C40, lambda uc: uc.mem_write(R(uc, UC_X86_REG_R9), F(W["nrm"][struct.unpack("<I", uc.mem_read(R(uc, UC_X86_REG_RDX), 4))[0]])))
MATRIX = method(lambda uc: uc.mem_write(R(uc, UC_X86_REG_RDX), F(W["m"])) or R(uc, UC_X86_REG_RDX))


def gather(uc):
    def vec(p, data, n):
        uc.mem_write(p, struct.pack("<IIQII", n, 0, e.put(data or bytes(16)), n, 0x80000000))
    ids = lambda n: b"".join(struct.pack("<4I", k, 0, 0, 0) for k in range(n))
    vec(slot(uc, 6), ids(len(W["grids"])), len(W["grids"]))
    vec(slot(uc, 7), ids(len(W["nrm"])), len(W["nrm"]))
    vec(slot(uc, 8), F(W["dist"]), len(W["dist"]))


def cache(uc):
    g = W["grids"][struct.unpack("<I", uc.mem_read(R(uc, UC_X86_REG_RDX), 4))[0]]
    uc.mem_write(R(uc, UC_X86_REG_R9), struct.pack("<Q", e.put(F(g["B"]))))
    uc.mem_write(slot(uc, 5), struct.pack("<Q", e.put(F(g["C"]))))
    return len(g["B"]) // 3


mock(0x18018B750, gather)
mock(0x180AA0870, cache)


CAMERA = method(lambda uc: W["cam"])


def hit(uc):
    uc.mem_write(R(uc, UC_X86_REG_R9), F(W["P"]))
    uc.mem_write(slot(uc, 5), F([0.0, 0.0, 1.0]))


mock(0x1802EB040, hit)


def ring(k):
    fresh()
    c = dict(R=pick(4, 1400) if k % 3 else r.choice([4.0, 64.0, 1024.0]), C=[pick(-3000, 3000) for _ in range(3)], n=unit())
    if k == 1: c["n"] = [1.0, 0.0, 0.0]
    if k == 2: c["n"] = [f32(x * f32(0.7)) for x in c["n"]]
    c["frac"] = [3.4028234663852886e38 if r.random() < 0.35 else pick(0, 1.2) for _ in range(128)]
    if k == 5: c["frac"] = [3.4028234663852886e38] * 128
    W.update(valid=1, frac=c["frac"])
    t = e.put(bytes(0x1800))
    u.mem_write(t + 0xFC, struct.pack("<i", 1))
    u.mem_write(t + 0x110, F([c["R"]]))
    u.mem_write(t + 0x2A0, F(c["n"]))
    u.mem_write(t + 0x27C, F(c["C"]))
    for name, p in (("flat", 0), ("out", 1)):
        e.call(0x1802EC2C0, [t, p])
        c["N"] = bits(t + 0x11A0, 1)[0]
        c[name] = bits(t + 0x11A4, 3 * c["N"])
    c["frac"] = c["frac"][:c["N"]]
    return c


def normal(k):
    fresh()
    p = [pick(-500, 500) for _ in range(3)]
    act, R0 = r.random() < 0.7, pick(8, 200)
    rad = R0 if act else min(max(R0, 16.0), 64.0)
    near = lambda: [f32(x + r.uniform(-rad, rad)) for x in p]
    grid = lambda: dict(B=[x for _ in range(9) for x in near()], C=[x for _ in range(9) for x in unit()])
    c = dict(p=p, R=R0, active=act, nrm=[unit() for _ in range(1 + k % 4)], grids=[grid() for _ in range((k // 2) % 4)])
    c["dist"] = [0.0] + [pick(0, 1.2 * rad) for _ in c["nrm"][1:]]
    if k == 3: c["nrm"], c["dist"], c["grids"] = [[0.0, 0.0, 1.0], [0.0, 0.0, -1.0]], [0.0, 0.0], []
    m = e.put(bytes(64))
    e.call(0x180BF5070, [e.putf(*[pick(-170, 170) for _ in range(3)]), m])
    c["m"] = [0.0 if x == 0 else x for x in e.readf(m, 12)]
    W.update(c, valid=1)
    # world point: M · p, so the function's inverse brings it back near p
    w = [f32(sum(c["m"][4 * i + j] * p[j] for j in range(3))) for i in range(3)]
    c["w"] = w
    sc = e.put(bytes(0x900))
    u.mem_write(sc + 0x14, struct.pack("<i", 1 if act else 0))
    node = e.put(struct.pack("<Q", e.put(struct.pack("<21Q", *([0] * 20 + [MATRIX])))))
    out = e.put(bytes(16))
    e.call(0x180186C60, [sc, out, e.put(struct.pack("<QIIQ", node, 0, 0, 0)), e.putf(*w)], [("f", R0)])
    c["out"] = bits(out, 3)
    return c


def move(k):
    fresh()
    u.mem_write(FARZ, struct.pack("<Q", e.putf(65536.0)))
    cam = e.put(bytes(0x1000))
    c = dict(op=10 + (k & 1), w=1280, h=720, o=[pick(-900, 900) for _ in range(3)], ang=[pick(-80, 80), pick(-170, 170), 0.0], fov=90, near=8, far=16384)
    e.call(0x181420D00, [cam])
    e.call(0x181422E20, [cam], xmm={1: c["w"], 2: c["h"]})
    e.call(0x181422850, [cam, e.putf(*c["o"])])
    e.call(0x1814229B0, [cam], xmm={1: c["fov"], 2: c["near"], 3: c["far"]})
    e.call(0x181422780, [cam, e.putf(*c["ang"])])
    fw = e.put(bytes(16))
    e.call(0x1814223C0, [cam, fw])
    f = e.readf(fw, 3)
    dist = r.uniform(100, 900)
    c["P"] = [f32(c["o"][i] + dist * f[i] + r.uniform(-60, 60)) for i in range(3)]
    # every fourth: the line seen end on
    c["n"] = [f32((c["P"][i] - c["o"][i]) / sum((c["P"][j] - c["o"][j]) ** 2 for j in range(3)) ** 0.5) for i in range(3)] if k % 4 == 3 else unit()
    c["xy"] = [pick(0, 1280), pick(0, 720)]
    W.update(valid=0, P=c["P"], cam=cam)
    view = e.put(struct.pack("<Q", e.put(struct.pack("<7Q", *([0] * 6 + [CAMERA])))) + bytes(0x2000))
    t = e.put(bytes(0x1800))
    u.mem_write(t + 0xFC, struct.pack("<i", c["op"]))
    u.mem_write(t + 0x10C, b"\1")
    u.mem_write(t + 0x2AC, F(c["n"]))
    e.call(0x1802EB460, [t, view, e.putf(*c["xy"]), 1])
    c["out"] = bits(t + 0x27C, 3)
    return c


# the three ray reciprocals of 0x18138dc20's slab test only (one leaf in a box far around the rays: no slab decides)
RCP = (0x18138DCF8, 0x18138DD1F, 0x18138DD46)


def rcp(addr, x):
    if addr not in RCP:
        raise RuntimeError("rcpps at %x" % addr)
    return struct.unpack("<I", F([f32(1 / struct.unpack("<f", struct.pack("<I", x))[0])]))[0]


e.rcp = rcp


def leaf(k):
    fresh()
    n = 6
    tris = [dict(v=[[pick(-90, 90) for _ in range(3)] for _ in range(3)], two=r.random() < 0.3) for _ in range(n)]
    recs = bytearray()
    for t in tris:
        p = e.put(F([0.0] + [x for v in t["v"] for x in v]) + struct.pack("<II", 2 if t["two"] else 0, 0))
        e.call(0x181397A90, [p])
        recs += e.read(p, 48)
    env = bytearray(0x200)
    p32 = lambda i, v: struct.pack_into("<I", env, 4 * i, v)
    p64 = lambda i, v: struct.pack_into("<Q", env, 4 * i, v)
    struct.pack_into("<6f", env, 4, -1e4, -1e4, -1e4, 1e4, 1e4, 1e4)
    p32(0x18, 1); p32(0x20, 31); p32(0x21, 0x7FFFFFFF); p32(0x22, 1); p32(0x23, 1)
    p64(0x1A, e.put(struct.pack("<II", 3, n)))
    p64(0x2A, e.put(struct.pack("<%dI" % n, *range(n))))
    p64(0x24, e.put(struct.pack("<QQ", 0, e.put(bytes(recs)))))
    rays = []
    s0 = [1 if r.random() < 0.5 else -1 for _ in range(3)]  # the packet's rays share their direction signs
    for _ in range(4):
        o = [f32(-s0[i] * r.uniform(60, 200)) for i in range(3)]
        to = [r.uniform(-50, 50) for _ in range(3)]
        d = [f32(to[i] - o[i]) for i in range(3)]
        ln = f32(f32(f32(f32(d[0] * d[0]) + f32(d[1] * d[1])) + f32(d[2] * d[2])) ** 0.5)
        rays.append([o, [f32(x / ln) for x in d]])
    lanes = b"".join(F([ray[a][i] for ray in rays]) for a in (0, 1) for i in range(3))
    res = e.put(bytes(0x2200))
    u.mem_write(res + 0x10, struct.pack("<QII", res + 0x20, 0x20, 0x80000000))
    for at in (0x1A20, 0x1BF8, 0x1DD0, 0x1FA8):
        u.mem_write(res + at + 8, struct.pack("<QII", res + at + 0x18, 8, 0x80000000))
    sign = sum(1 << i for i in range(3) if s0[i] < 0)
    e.call(0x18138DC20, [e.put(bytes(env)), e.put(lanes), e.putf(0, 0, 0, 0), e.putf(1e4, 1e4, 1e4, 1e4)], [sign, res, 0, 0, 0, 0])
    cnt = bits(res, 1)[0]
    hits, ptr = [], struct.unpack("<Q", e.read(res + 0x10, 8))[0]
    for h in range(cnt):
        ids, t = bits(ptr + 0xD0 * h + 0x30, 4), bits(ptr + 0xD0 * h + 0x40, 4)
        hits += [[lane, ids[lane], t[lane]] for lane in range(4) if ids[lane] != 0xFFFFFFFF]
    return dict(tris=tris, rays=rays, hits=hits)


out = dict(ring=[ring(k) for k in range(9)], normal=[normal(k) for k in range(20)], move=[move(k) for k in range(16)], leaf=[leaf(k) for k in range(12)])
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "displacement", "disp-ring.vectors.json"), "w", newline="\n") as fh:
    fh.write("{\n" + ",\n".join('"%s": [\n%s\n]' % (k, ",\n".join(json.dumps(c, separators=(",", ":")) for c in v)) for k, v in out.items()) + "\n}\n")
print({k: len(v) for k, v in out.items()}, sum(len(c["hits"]) for c in out["leaf"]), "leaf hits")

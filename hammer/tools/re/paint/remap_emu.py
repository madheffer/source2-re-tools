"""hammer.dll 20261112's heuristic blend-data remap 0x1802b9480 in unicorn: vectors for
web/src/features/remap-blend-data/heuristic-remap.ts.

python tools/re/paint/remap_emu.py   (writes web/src/features/remap-blend-data/heuristic-remap.vectors.json; the
target's rows as the source vertex each took, -1 for none)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import e, fresh, method  # noqa: E402
from hammer_emu import f32  # noqa: E402

r = random.Random(11)


def unit():
    v = [r.gauss(0, 1) for _ in range(3)]
    n = sum(x * x for x in v) ** 0.5
    return [f32(x / n) for x in v]


def cloud(n, k, grid):
    p = [[f32(round(r.uniform(-k, k) / 8) * 8 if grid else r.uniform(-k, k)) for _ in range(3)] for _ in range(n)]
    return dict(pos=p, nrm=[unit() for _ in range(n)], uv=[[f32(r.uniform(-2, 2)) for _ in range(2)] for _ in range(n)])


flat = lambda a: [x for v in a for x in v]
lohi = lambda a, k: [min(v[i] for v in a) for i in range(k)] + [max(v[i] for v in a) for i in range(k)]


def block(b, values):
    out = b""
    for a, k in ((b["pos"], 3), (b["nrm"], 3), (b["uv"], 2), (values, 4)):
        out += struct.pack("<iiQQ", len(a), 0, e.put(struct.pack("<%df" % (len(a) * k), *flat(a))), 0)
    return out + struct.pack("<6f", *lohi(b["pos"], 3)) + struct.pack("<4f", *lohi(b["uv"], 2))


nop = method(lambda uc: 0)
out = []
for i in range(24):
    s, t = cloud(r.randint(1, 30), 64, i % 3 == 0), cloud(r.randint(1, 30), 64, i % 3 == 0)
    if i % 4 == 1:  # the same vertices in another order, moved a little
        order = list(range(len(s["pos"])))
        r.shuffle(order)
        t = {k: [s[k][j] for j in order] for k in s}
    if i == 5:  # one point on itself: the scales are 1 / 0
        s = t = cloud(1, 0, True)
    w = [f32(r.randint(0, 1000) / 1000) for _ in range(3)]
    fresh()
    vals = [[float(j)] * 4 for j in range(len(s["pos"]))]
    # +0x148's four arrays then the bounds, as the block at +0x38
    o = bytearray(0x1D0)
    a = block(s, vals); o[0x38:0x38 + len(a)] = a
    a = block(t, [[9.0] * 4 for _ in t["pos"]]); o[0x148:0x148 + len(a)] = a
    obj, count = e.put(bytes(o)), e.put(bytes(8))
    fn = e.put(bytes(0x38) + struct.pack("<Q", e.put(struct.pack("<Q", e.put(struct.pack("<8Q", *[nop] * 8))))))
    e.call(0x1802B9480, [obj], stack=[count, fn], xmm={1: w[0], 2: w[1], 3: w[2]})
    n = struct.unpack("<i", e.read(count, 4))[0]
    rows = struct.unpack("<%df" % (4 * len(t["pos"])), e.read(struct.unpack("<Q", bytes(o[0x198:0x1A0]))[0], 16 * len(t["pos"])))
    out.append(dict(s={k: flat(v) for k, v in s.items()}, t={k: flat(v) for k, v in t.items()}, w=w, outside=n, first=rows[::4]))
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "remap-blend-data", "heuristic-remap.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
print(len(out), sum(c["outside"] for c in out))

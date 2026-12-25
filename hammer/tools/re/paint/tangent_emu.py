"""hammer.dll 20261112's vertex tangent 0x180d1d8a0(gu, gv, normal, out) in unicorn: vectors for
web/src/features/static-overlays/overlay-geometry.ts vertexTangent.

python tools/re/paint/tangent_emu.py   (writes web/src/features/static-overlays/overlay-tangent.vectors.json; the
results as float32 bits)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import e, fresh  # noqa: E402
from hammer_emu import f32  # noqa: E402

r = random.Random(3)
vec = lambda k: [f32(r.uniform(-k, k)) for _ in range(3)]


def unit(v):
    n = sum(x * x for x in v) ** 0.5
    return [f32(x / n) for x in v]


cases = [(vec(9), vec(9), unit(vec(1))) for _ in range(40)]
cases += [([0, 0, 0], vec(2), unit(vec(1))) for _ in range(6)] + [([0, 0, 0], [0, 0, 0], n) for n in ([0, 0, 1], [0, 0, -1], [0, 0, 0], [f32(.0005), 0, 1])]
cases += [([1, 0, 0], [0, 1, 0], [0, 0, 1]), ([1, 0, 0], [0, -1, 0], [0, 0, 1]), ([0, 0, 1], [0, 1, 0], [0, 0, 1]), (vec(1e-8), vec(1e-8), unit(vec(1)))]
out = []
for gu, gv, n in cases:
    fresh()
    p = [e.put(struct.pack("<4f", *v, 0)) for v in (gu, gv, n)]
    o = e.put(bytes(16))
    e.call(0x180D1D8A0, [*p, o])
    out.append(dict(gu=gu, gv=gv, n=n, out=list(struct.unpack("<4I", e.read(o, 16)))))
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "static-overlays", "overlay-tangent.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")

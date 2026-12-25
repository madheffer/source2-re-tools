"""hammer.dll 20261112's 0x180d212f0(p[3], uv[3], texture size, &U, &V, &scale) in unicorn: the expected outputs of
web/src/lib/mesh/face-uv-fit.ts uvRecord (the parameters fitted to a triangle's UVs).

python tools/re/meshutils/uv_record_emu.py   (writes web/src/lib/mesh/uv-record.vectors.json; outputs are float32 bits)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
from hammer_emu import HammerEmu, f32  # noqa: E402

e, r, out = HammerEmu(), random.Random(212), []
for k in range(64):
    o, s = [r.uniform(-12000, 12000) for _ in range(3)], r.choice([4, 64, 700])
    p = [[f32(c + r.uniform(-s, s)) for c in o] for _ in range(3)]
    uv = [[f32(r.uniform(-9, 9)), f32(r.uniform(-9, 9))] for _ in range(3)]
    if k % 8 == 7:
        uv = [uv[0]] * 3  # no fit
    size = r.choice([[1, 1], [512, 512], [1024, 256], [128, 2048]])
    q = e.put(bytearray(48))
    ok = e.call(0x180d212f0, [e.putf(*sum(p, [])), e.putf(*sum(uv, [])), struct.unpack("<Q", struct.pack("<2f", *size))[0], q], [q + 16, q + 32])
    out.append(dict(p=p, uv=uv, size=size, ok=ok & 1, out=list(struct.unpack("<10I", e.read(q, 40)))))
path = os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "mesh", "uv-record.vectors.json")
with open(path, "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
print(len(out), "cases", sum(c["ok"] for c in out), "fitted")

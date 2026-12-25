"""meshsystem.dll 20261124's packed vertex normal + tangent decoder 0x18002cd90 in unicorn: vectors for
web/src/lib/vmdl/packed-normal.ts.

python tools/re/paint/packed_normal_emu.py   (writes web/src/lib/vmdl/packed-normal.vectors.json: [format, word, the
seven floats' bits])
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
from hammer_emu import HammerEmu  # noqa: E402

e = HammerEmu(dll="meshsystem_20261124.dll")
r = random.Random(5)
words = [0, 0xFFFFFFFF, 0x80808080, 0x40C0C040, 0x00FFFF00, 1, 0x7FFFF001] + [r.getrandbits(32) for _ in range(250)]
out = []
for fmt in (28, 42):
    for w in words:
        e.fresh()
        layout = e.put(struct.pack("<Q", e.put(b"\xff" * 0x40)))
        rec = e.put(bytes(0x48))
        e.call(0x18002CD90, [layout, fmt, e.put(struct.pack("<I", w)), rec])
        out.append([fmt, w, *struct.unpack("<7I", e.read(rec + 0xC, 28))])
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "vmdl", "packed-normal.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")

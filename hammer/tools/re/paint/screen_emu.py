"""WorldToScreen 0x181423140 (through 0x180c017c0) of hammer.dll 20261112 in unicorn: vectors for
web/src/lib/view/world-to-screen.ts.   python tools/re/paint/screen_emu.py"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
from hammer_emu import HammerEmu  # noqa: E402

e = HammerEmu()
R = random.Random(5)
out = []
for i in range(48):
    e.fresh()
    m = [R.uniform(-2, 2) for _ in range(12)] + ([0, 0, 0, 1] if i % 3 == 0 else [R.uniform(-1, 1) for _ in range(3)] + [R.uniform(-300, 300)])
    p, wh = [R.uniform(-900, 900) for _ in range(3)], [R.randint(100, 2600), R.randint(100, 1500)]
    cam = bytearray(0x400)
    struct.pack_into("<2f", cam, 0x3C, *wh)
    struct.pack_into("<16f", cam, 0x2D8, *m)
    o = e.put(bytes(8))
    e.call(0x181423140, [e.put(cam), o, e.putf(*p)])
    out.append(dict(m=list(struct.unpack("<16f", cam[0x2D8:0x318])), p=list(struct.unpack("<3f", struct.pack("<3f", *p))), wh=wh, s=e.readf(o, 2)))
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "view", "world-to-screen.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
print("done")

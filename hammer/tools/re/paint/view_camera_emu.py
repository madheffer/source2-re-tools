"""hammer.dll 20261112's view camera (CCamera at CBindableCamera +0x8b0) in unicorn: vectors for
web/src/features/viewport/view-camera.ts. Runs the ctor 0x181420d00, the viewport 0x181422e20, the frame 0x181422830, the angles
0x181422780, the 2D basis 0x181422b40, the position 0x181422850, SetPerspective 0x1814229b0 / SetOrtho 0x181422890;
reads the view-projection +0x2d8, its inverse +0x318, forward / left / up 0x1814223c0 / 0x1814223d0 / 0x181422400, segments 0x181420e60 and WorldToScreen
0x181423140.

python tools/re/paint/view_camera_emu.py   (writes web/src/features/viewport/view-camera.vectors.json; floats as float32 bits)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import e, fresh, u  # noqa: E402
from hammer_emu import f32  # noqa: E402

for d in e.pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports:
        if i.name == b"g_flToolsDefaultFarZ":
            FARZ = i.address
r = random.Random(17)
pick = lambda a, b: f32(r.uniform(a, b))
bits = lambda p, n: list(struct.unpack("<%dI" % n, e.read(p, 4 * n)))
TOP = [[0, 0, -1], [-1, 0, 0], [0, 1, 0]]
FRONT = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
SIDE = [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]
CASES = []
for k in range(14):
    CASES.append(dict(kind=3, w=r.choice([1280, 733, 960]), h=r.choice([720, 401, 1111]), o=[pick(-4000, 4000) for _ in range(3)],
                      ang=[pick(-89, 89), pick(-400, 400), 0.0], fov=r.choice([90, 60, 75.5, 120]), near=8, far=r.choice([16384, 50000.5]),
                      last=("persp" if k % 2 else "basis"), frame=(k % 5 == 4)))
CASES[0]["ang"] = [0.0, 0.0, 0.0]
CASES[1]["ang"] = [89.0, 90.0, 0.0]
for k, (b, last) in enumerate((b, l) for b in (TOP, FRONT, SIDE) for l in ("persp", "basis")):
    CASES.append(dict(kind=2, w=r.choice([1280, 733]), h=r.choice([720, 401]), o=[pick(-4000, 4000) for _ in range(3)], basis=b, scale=r.choice([0.25, 1, f32(2.7)]), near=8, far=16384, last=last))


def run(c):
    fresh()
    u.mem_write(FARZ, struct.pack("<Q", e.putf(65536.0)))
    C = e.put(bytes(0x1000))
    e.call(0x181420D00, [C])
    e.call(0x181422E20, [C], xmm={1: c["w"], 2: c["h"]})
    e.call(0x181422850, [C, e.putf(*c["o"])])

    def proj():
        if c["kind"] == 3:
            e.call(0x1814229B0, [C], xmm={1: c["fov"], 2: c["near"], 3: c["far"]})
        else:
            e.call(0x181422890, [C], xmm={1: c["scale"], 2: c["near"], 3: c["far"]})
    proj()
    if c["kind"] == 3:
        if c["frame"]:
            t = e.put(bytes(48))
            e.call(0x180BF5070, [e.putf(pick(-60, 60), pick(-170, 170), pick(-60, 60)), t])
            c["frame"] = bits(t, 12)
            e.call(0x181422830, [C, t])
        e.call(0x181422780, [C, e.putf(*c["ang"])])
    else:
        e.call(0x181422B40, [C] + [e.putf(*v) for v in c["basis"]])
    if c["last"] == "persp":
        proj()
    out = dict(c, vp=bits(C + 0x2D8, 16), inv=bits(C + 0x318, 16), yaw=e.readf(C, 1)[0])
    t = e.put(bytes(16))
    out["fwd"] = []
    for fn in (0x1814223C0, 0x1814223D0, 0x181422400):  # forward, left, up
        e.call(fn, [C, t])
        out["fwd"] += bits(t, 3)
    out["seg"], out["scr"] = [], []
    for _ in range(3):
        p, a, b = [pick(0, c["w"]), pick(0, c["h"])], e.put(bytes(16)), e.put(bytes(16))
        e.call(0x181420E60, [C, e.putf(*p), a, b], [0])
        out["seg"].append([p, bits(a, 3), bits(b, 3)])
        q = [pick(-4000, 4000) for _ in range(3)]
        e.call(0x181423140, [C, a, e.putf(*q)])
        out["scr"].append([q, bits(a, 2)])
    return out


out = [run(c) for c in CASES]
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "viewport", "view-camera.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
print(len(out), "cases")

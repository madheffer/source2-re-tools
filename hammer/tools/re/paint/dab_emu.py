"""hammer.dll 20261112's brush maths in unicorn: the expected outputs of web/src/features/paint/paintbrush.ts and noise.ts.

- 0x180357f40(stroke, brush, params): one dab; its tail jump to the commit 0x180358780 returns at once (V_powf is
  tier0's own);
- 0x1803581f0(stroke, params): the flood.

stroke: +0x70 the target (+0x88 count, +0x90 positions, +0xa8 normals), +0x90 + mode*0x18 the base float4s, +0x118 +
mode*0x18 the count, +0x120 + mode*0x18 the delta float4s. brush: hit, normal, radius, radius^2, backface, +0x24 noise
{type, seed, octaves, scale, intensity, relative}. params: target, mask, floor, strength, hardness, mode, write[4],
every layer enabled, allow lowering.

python tools/re/paint/dab_emu.py   (writes web/src/features/paint/dab.vectors.json; the deltas are float32 bits)
"""
import json, os, random, struct, sys
import capstone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
from hammer_emu import HammerEmu, f32  # noqa: E402

DAB, FLOOD, COMMIT = 0x180357f40, 0x1803581f0, 0x180358780
e = HammerEmu()
e.u.mem_write(COMMIT, b"\xc3")
# the noise tables' static initializers
md, start = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64), 0x180058b20
for i in md.disasm(e.read(start, 0x150), start):
    if i.mnemonic == "ret" and i.address < 0x180058c70:
        e.call(start)
    if i.mnemonic in ("ret", "int3"):
        start = i.address + i.size
e.img = e.read(e.base, len(e.img))

r = random.Random(27)
pick = lambda a, b: f32(r.uniform(a, b))
unit = lambda: (lambda v: [f32(c / max(1e-9, sum(x * x for x in v) ** 0.5)) for c in v])([r.gauss(0, 1) for _ in range(3)])


def case(k):
    mode, flood, n = k % 6, k % 5 == 4, 8
    radius = pick(20, 400)
    hit = [pick(-4000, 4000) for _ in range(3)]
    reach = radius * 0.75
    c = dict(
        flood=flood, mode=mode, hit=hit, normal=unit(), radius=radius, backface=r.random() < 0.3,
        noise=dict(type=int(r.random() < 0.4), seed=r.randrange(50), octaves=r.randrange(1, 7), scale=pick(0.001, 0.2),
                   intensity=pick(0.2, 4), relative=r.random() < 0.5),
        target=[pick(0, 1) for _ in range(4)], mask=[r.choice([0.0, 1.0, 1.0]) for _ in range(4)],
        floor=[0.0, 0.0, 0.0, r.choice([0.0, 1.0, f32(1 / 255)])] if mode < 2 else [0.0] * 4,
        strength=f32(pick(0, 1) * (-1 if mode == 4 and r.random() < 0.3 else 1)), hardness=pick(-0.1, 1.1),
        write=[r.random() < 0.8 for _ in range(4)], all=r.random() < 0.3, lower=r.random() < 0.7,
        pos=[[f32(h + r.uniform(-reach, reach)) for h in hit] for _ in range(n)], nrm=[unit() for _ in range(n)],
        base=[[pick(0, 1) for _ in range(4)] for _ in range(n)],
        delta=[[0.0 if flood else pick(-0.5, 0.5) for _ in range(4)] for _ in range(n)])
    return c


def run(c):
    n = len(c["pos"])
    fl = lambda rows: e.putf(*[x for v in rows for x in v])
    tgt = bytearray(0x100)
    struct.pack_into("<i4xQ", tgt, 0x88, n, fl(c["pos"]))
    struct.pack_into("<Q", tgt, 0xa8, fl(c["nrm"]))
    st, m = bytearray(0x200), c["mode"] * 0x18
    struct.pack_into("<Q", st, 0x70, e.put(tgt))
    dp = fl(c["delta"])
    struct.pack_into("<Q", st, 0x90 + m, fl(c["base"]))
    struct.pack_into("<i", st, 0x118 + m, n)
    struct.pack_into("<Q", st, 0x120 + m, dp)
    nz = c["noise"]
    br = struct.pack("<8fB3x3i2fB3x", *c["hit"], *c["normal"], c["radius"], f32(c["radius"] * c["radius"]), c["backface"],
                     nz["type"], nz["seed"], nz["octaves"], nz["scale"], nz["intensity"], nz["relative"])
    pa = struct.pack("<14fi6B2x", *c["target"], *c["mask"], *c["floor"], c["strength"], c["hardness"], c["mode"],
                     *c["write"], c["all"], c["lower"])
    s, p = e.put(st), e.put(pa)
    e.call(FLOOD, [s, p]) if c["flood"] else e.call(DAB, [s, e.put(br), p])
    c["out"] = [list(struct.unpack("<4I", e.read(dp + 16 * i, 16))) for i in range(n)]
    return c


out = []
for k in range(48):
    e.fresh()
    out.append(run(case(k)))
path = os.path.join(HERE, "..", "..", "..", "web", "src", "features", "paint", "dab.vectors.json")
with open(path, "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
print(len(out), "cases")

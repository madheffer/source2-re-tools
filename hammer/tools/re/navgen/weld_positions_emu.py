"""Run hammer.dll 20261112's position weld 0x180ca2fe0(positions, tris, &outVerts, &outIdx) in unicorn (the step
0x180cc46f0 ends with; docs/re/NAV_TOOL.md §8 WP2, gather/gravity-mesh.ts weldPositions).

    python weld_positions_emu.py <out.json>
Writes {"cases": [[x,y,z, ...] (3 per position, a multiple of 9)], "outs": [{"v": [bits...], "i": [...]}]}.
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402

F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]


def run(pos):
    e = weld_emu.Emu()
    u = e.u
    p = e.put(struct.pack("<%df" % len(pos), *pos))
    ov = e.put(struct.pack("<iiQii", 0, 0, 0, 0, 0))
    oi = e.put(struct.pack("<iiQii", 0, 0, 0, 0, 0))
    e.call(0x180ca2fe0, p, len(pos) // 9, ov, oi)
    n, _, vp = struct.unpack("<iiQ", u.mem_read(ov, 16))
    m, _, ip = struct.unpack("<iiQ", u.mem_read(oi, 16))
    return {"v": list(struct.unpack("<%dI" % (3 * n), u.mem_read(vp, 12 * n))) if n else [],
            "i": list(struct.unpack("<%di" % m, u.mem_read(ip, 4 * m))) if m else []}


rnd = random.Random(3)
cases = []
grid = [F(x) for x in (0.0, 1.0, -1.0, 2.5, 1e-3, 1024.0)]
for n in (1, 2, 5, 40, 300):
    cases.append([rnd.choice(grid) for _ in range(9 * n)])
cases.append([0.0, 0.0, 0.0, -0.0, 0.0, 0.0, 0.0, -0.0, -0.0] * 3)
cases.append([F(rnd.uniform(-500, 500)) for _ in range(9 * 50)])
outs = [run(c) for c in cases]
json.dump({"cases": cases, "outs": outs}, open(sys.argv[1], "w"), separators=(",", ":"))
for c, o in zip(cases, outs):
    print(len(c) // 3, "positions", len(o["v"]) // 3, "unique")

"""The oriented tile merge vectors: navsystem.dll 20261124's 0x1800926f0(field, &vd, &polys) run in unicorn.

    python oriented_merge_emu.py <out.json> [count] [seed]

The field holds only what 0x1800926f0 reads: +0x100 / +0x108 the region class bytes, +0x118 / +0x120 one CUtlVector
per region of 0x18-byte vertices (position, then up: three floats each), three per triangle. vd (positions +0x00,
records +0x18) and the poly vector may already hold entries (records present or not: the default-gravity branch
0x180092950 tests the records count). Out: {pos, recs, polys}.
"""
import json, random, struct, sys
from nav_emu import NavEmu, pack_positions, pack_records, pack_poly, unpack_poly, unpack_positions, unpack_records

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]


def run(case):
    e = NavEmu()
    fd = e.put(b"\0" * 0x150)
    regs = []
    for r in case["regions"]:
        data = b"".join(struct.pack("<6f", *v["pos"], *v["up"]) for v in r["verts"])
        regs.append(struct.pack("<iiQii", len(r["verts"]), 0, e.put(data) if data else 0, len(r["verts"]), 0))
    e.u.mem_write(fd + 0x118, struct.pack("<iiQ", len(regs), 0, e.put(b"".join(regs)) if regs else 0))
    cls = bytes(r["cls"] for r in case["regions"])
    e.u.mem_write(fd + 0x100, struct.pack("<iiQ", len(cls), 0, e.put(cls) if cls else 0))
    vd = e.put(b"\0" * 0x30)
    e.utlvec_at(vd, pack_positions(case["pos"]), 0x18)
    e.utlvec_at(vd + 0x18, pack_records(case["recs"]), 0x10)
    polys = e.utlvec([pack_poly(p) for p in case["polys"]], 0x88)
    e.call(0x1800926f0, fd, vd, polys)
    return {"pos": unpack_positions(e.read_utlvec(vd, 0x18)), "recs": unpack_records(e.read_utlvec(vd + 0x18, 0x10)),
            "polys": [unpack_poly(b) for b in e.read_utlvec(polys, 0x88)]}


def up(rng):
    k = rng.random()
    if k < 0.4:
        return [0.0, 0.0, 1.0]  # gravity (0, 0, -1): the default record
    if k < 0.5:
        return [-0.0, 0.0, 1.0]
    v = [rng.gauss(0, 1) for _ in range(3)]
    l = sum(a * a for a in v) ** 0.5 or 1
    return [f32(a / l) for a in v]


def case(rng):
    pos, recs, polys = [], [], []
    for _ in range(rng.choice([0, 0, 2, 5])):
        pos.extend([f32(rng.uniform(-100, 100)) for _ in range(3)])
    if pos and rng.random() < 0.5:
        recs = [{"dir": [0.0, 0.0, -1.0], "isDefault": True} for _ in range(len(pos) // 3)]
    for _ in range(rng.choice([0, 1])):
        polys.append({"count": 3, "verts": [0, 0, 0], "normal": [0.0, 0.0, 1.0], "b40": 0})
    regions = []
    for _ in range(rng.randint(0, 4)):
        n = rng.choice([0, 1, 2, 4])
        same = up(rng) if rng.random() < 0.5 else None
        verts = []
        for _ in range(n * 3):
            verts.append({"pos": [f32(rng.uniform(-500, 500)) for _ in range(3)], "up": same or up(rng)})
        regions.append({"cls": rng.choice([0, 1, 2, 3]), "verts": verts})
    return {"pos": pos, "recs": recs, "polys": polys, "regions": regions}


if __name__ == "__main__":
    out_path = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 926)
    cases = []
    for k in range(count):
        c = case(rng)
        c["result"] = run(c)
        print(k, len(c["result"]["polys"]), "polys", len(c["result"]["recs"]), "recs", flush=True)
        cases.append(c)
    json.dump(cases, open(out_path, "w"))

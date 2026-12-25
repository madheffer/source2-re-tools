"""Run hammer.dll 20261112's ladder-top closest point 0x18123ad90 (corner fan, each triangle through 0x180c387a0) in
unicorn: the expected outputs of web/src/lib/navgen/output-ladders.ts closestOnArea / closestOnTriangleH.

    python ladder_top_emu.py web/src/lib/navgen/output-ladders.vectors.json
case: {"p": [3], "c": [[x, y, z], ...] (corners)}; out: [{"case", "tri": [3] (0x180c387a0(p, c0, c1, c2)),
"area": [3] (0x18123ad90(n, corners, p))}]. Uses weld_emu.py's emulator (hammer + relocated tier0).
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402

f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
R = random.Random(20261219)


def cases():
    out = []
    for i in range(300):
        n = 3 if i < 120 else R.randint(1, 8)
        base = [R.uniform(-50, 50), R.uniform(-50, 50), R.uniform(-5, 5)]
        c = [[f32(base[0] + R.uniform(-40, 40)), f32(base[1] + R.uniform(-40, 40)), f32(base[2] + R.uniform(-8, 8))]
             for _ in range(n)]
        if i % 7 == 3 and n >= 3:  # degenerate: a repeated corner
            c[1] = list(c[0])
        if i % 11 == 5 and n >= 3:  # collinear
            c[2] = [f32((c[0][k] + c[1][k]) * 0.5) for k in range(3)]
        p = [f32(base[0] + R.uniform(-80, 80)), f32(base[1] + R.uniform(-80, 80)), f32(base[2] + R.uniform(-30, 60))]
        if i % 5 == 0:
            p = list(c[R.randrange(n)])
        out.append({"p": p, "c": c})
    return out


def run(e, case):
    p, c = case["p"], case["c"]
    pp = e.put(struct.pack("<3f", *p))
    cp = e.put(struct.pack("<%df" % (3 * len(c)), *[x for q in c for x in q]))
    out = e.put(b"\0" * 16)
    res = {}
    if len(c) >= 3:
        e.call(0x180c387a0, out, pp, cp, cp + 12, stack=[cp + 24])
        res["tri"] = list(struct.unpack("<3f", e.u.mem_read(out, 12)))
    out2 = e.put(b"\0" * 16)
    e.call(0x18123ad90, out2, len(c), cp, pp)
    res["area"] = list(struct.unpack("<3f", e.u.mem_read(out2, 12)))
    return res


if __name__ == "__main__":
    cs = cases()
    res = []
    e = weld_emu.Emu()
    for c in cs:
        e.brk = weld_emu.HEAP  # the calls keep nothing: reuse the heap
        res.append({"case": c, "expect": run(e, c)})
    json.dump(res, open(sys.argv[1], "w"), separators=(",", ":"))
    print(len(res), "cases")

"""vphysics2.dll 20261124 RnHullCreate 0x1801ac5c0 (export 10; box shortcut RnHullCreateBox 0x1801ac890, hull build
0x1803843f0, writer 0x1801a7310) run in unicorn with default parameters (null) and with the caller's 0x20 bytes asking
for simplify methods 1 and 2; dumps the 0xf8-byte CRnHull and the Warning() lines for
web/src/lib/rnbuild/rn-hull-create.test.ts.

    python rnhull_cases.py <out.json>
"""
import json, math, random, struct, sys
from rb_emu import RbEmu, f32
from hull_cases import cases as hull_cases, DEFAULTS, pack, warning_text

RN_HULL_CREATE = 0x1801ac5c0


def cases():
    out = hull_cases()
    R = random.Random(5)
    for k, (h, c) in enumerate([((16, 16, 16), (0, 0, 0)), ((64, 8, 200), (-1024, 512, 96)), ((0.5, 3, 7), (3, 2, 1))]):
        pts = []  # boxes: the corners, some twice, a few with noise within 1/32
        for i in range(8 + 4 * k):
            cn = i % 8
            pts += [f32(c[0] + (h[0] if cn & 1 else -h[0]) + (R.uniform(-0.02, 0.02) if k == 2 else 0)),
                    f32(c[1] + (h[1] if cn & 2 else -h[1])), f32(c[2] + (h[2] if cn & 4 else -h[2]))]
        out.append(("box%d" % k, pts))
    pts = [f32(v) for i in range(7) for v in (i & 1, i >> 1 & 1, i >> 2 & 1)]  # 7 corners: hull path
    out.append(("box_missing_corner", pts))
    return out


def vec(e, p, off, n_per, fmt):
    n, q = e.i32(p + off), e.u64(p + off + 8)
    if n <= 0 or not q:
        return []
    k = n * n_per
    return list(struct.unpack("<%d%s" % (k, fmt), e.read(q, k * struct.calcsize(fmt))))


def dump(e, p):
    return {"head": e.fs(p, 0x70 // 4), "vertices": vec(e, p, 0x70, 3, "f"), "planes": vec(e, p, 0x88, 4, "f"),
            "flags": e.u32(p + 0xa0), "vertexEdges": vec(e, p, 0xb0, 1, "B"), "edges": vec(e, p, 0xc8, 4, "B"),
            "faces": vec(e, p, 0xe0, 1, "B")}


def run():
    e = RbEmu()
    res = []
    for name, pts in cases():
        for m in (None, 1, 2):
            e.reset()
            pp = e.putf(pts)
            prm = None if m is None else dict(DEFAULTS, simplifyMethod=m)
            pr = 0 if prm is None else e.put(pack(prm)[:0x20])
            p = e.call(RN_HULL_CREATE, len(pts) // 3, pp, 0, pr)
            d = {"hull": dump(e, p) if p else None, "warnings": [warning_text(e, f, a) for f, a in e.warnings]}
            nm = name if m is None else "%s_m%d" % (name, m)
            res.append({"name": nm, "points": pts, "params": prm, "out": d})
            print(nm, len(pts) // 3, "->", d["hull"] and len(d["hull"]["vertices"]) // 3, file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

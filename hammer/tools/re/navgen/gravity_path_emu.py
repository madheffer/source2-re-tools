"""Run hammer.dll 20261112's gravity path pieces in unicorn (docs/re/NAV_TOOL.md §8 WP2, gather/path-gravity.ts):
the spline 0x180c1b520 (mode 1, with its knots 0x180c1d7a0), AngleQuaternion 0x180c01a00, the samples 0x180c1aeb0
(t = i / n, n = floorf(length / 12)) and the query 0x180bc9660, on the 0xa0-byte object 0x180bc9ae0 builds.

    python gravity_path_emu.py <cases.json> <out.json>
cases: [{"p": [[x,y,z], ...], "a": [[pitch,yaw,roll], ...], "q": [[x,y,z], ...]}]
out:   [{"recs": [[9 floats], ...], "knots": [...], "total": f, "quats": [[4], ...], "samples": [[3], ...],
         "params": [...], "g": [[3], ...]}]
Uses weld_emu.py's emulator (hammer + relocated tier0, fake g_pMemAlloc). The bss constants the query reads are
written as their initialisers set them: 0x18251ce50 = (0, 0, 1, 0) (0x180058a60), 0x18677c0d0 = (0, 0, 0, 1)
(0x180048a80).
"""
import json, os, struct, sys, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_XMM1  # noqa: E402

F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]


def vec(e, obj, off, data, fmt, width):
    """A CUtlVector at obj+off (count, memory, alloc count) holding `data` rows of `width` items."""
    flat = [x for row in data for x in row] if width > 1 else list(data)
    p = e.put(struct.pack("<%d%s" % (len(flat), fmt), *flat)) if flat else 0
    e.u.mem_write(obj + off, struct.pack("<iiQi", len(data), 0, p, len(data)))


def run(case):
    e = weld_emu.Emu()
    u = e.u
    u.mem_write(0x18251ce50, struct.pack("<4f", 0, 0, 1, 0))
    u.mem_write(0x18677c0d0, struct.pack("<4f", 0, 0, 0, 1))
    pts, angs, qs = case["p"], case["a"], case["q"]
    obj = e.put(b"\0" * 0xa0)
    quats = []
    for a in angs:
        ap = e.put(struct.pack("<3f", *a))
        e.call(0x180c01a00, ap)
        x0 = u.reg_read(UC_X86_REG_XMM0)
        quats.append(list(struct.unpack("<4f", x0.to_bytes(16, "little"))))
    vec(e, obj, 0x50, quats, "f", 4)
    pp = e.put(struct.pack("<%df" % (3 * len(pts)), *[x for p in pts for x in p]))
    e.call(0x180c1b520, obj, pp, len(pts), 1)
    n = struct.unpack("<i", u.mem_read(obj, 4))[0]
    rp = struct.unpack("<Q", u.mem_read(obj + 8, 8))[0]
    recs = [list(struct.unpack("<9f", u.mem_read(rp + 0x24 * i, 0x24))) for i in range(n)]
    kn = struct.unpack("<i", u.mem_read(obj + 0x18, 4))[0]
    kp = struct.unpack("<Q", u.mem_read(obj + 0x20, 8))[0]
    knots = list(struct.unpack("<%df" % kn, u.mem_read(kp, 4 * kn))) if kn else []
    total = struct.unpack("<f", u.mem_read(obj + 0x48, 4))[0]
    ns = int(math.floor(F(total / F(12.0))))
    samples, params = [], []
    out = e.put(b"\0" * 16)
    for i in range(ns):
        t = F(F(i) / F(ns))
        e.call(0x180c1aeb0, obj, 0, out, 0, stack=(0,), xmm={UC_X86_REG_XMM1: t})
        samples.append(list(struct.unpack("<3f", u.mem_read(out, 12))))
        params.append(t)
    vec(e, obj, 0x68, samples, "f", 3)
    vec(e, obj, 0x80, params, "f", 1)
    g = []
    for q in qs:
        qp = e.put(struct.pack("<3f", *q))
        e.call(0x180bc9660, obj, out, qp)
        g.append(list(struct.unpack("<3f", u.mem_read(out, 12))))
    return {"recs": recs, "knots": knots, "total": total, "quats": quats, "samples": samples, "params": params, "g": g}


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    res = [run(c) for c in cases]
    json.dump(res, open(sys.argv[2], "w"))
    for c, r in zip(cases, res):
        print(len(c["p"]), "points", len(r["recs"]), "records", len(r["samples"]), "samples", r["g"][:2])

"""vphysics2.dll 20261124 hull build entry 0x1803843f0 (quantize, quickhull, extrusion fallback 0x180384ab0, simplify
driver 0x180385370 with methods 0x180396180 / 0x1803a3280 / 0x1803b39f0, cleanup, checks, scale, translate) run in
unicorn on point clouds, each with RnHullCreate's default parameters under the three simplify methods, plus parameter
cases (limits, passes, extrusion of flat input, warnings); dumps the error, the hull and the Warning() lines for
web/src/lib/rnbuild/qh-hull.test.ts.

    python hull_cases.py <out.json>
"""
import json, math, random, struct, sys
from rb_emu import RbEmu, f32
from qh_cases import clouds, dump

HULL_BUILD = 0x1803843f0
DEFAULTS = {"angle": 5.0, "minEdge": 0.0, "maxFaces": 256, "maxHalfEdges": 256, "maxVertices": 256, "simplifyPasses": 0,
            "simplifyMethod": 0, "cleanup": 1, "relativeWeld": 1, "warn": 0, "extrude": 0.0, "scale": 1.0,
            "minDepth": f32(0.01), "minRadius": 0.0}


def pack(p):
    return struct.pack("<ffiiiiiBBBBffff", p["angle"], p["minEdge"], p["maxFaces"], p["maxHalfEdges"], p["maxVertices"],
                       p["simplifyPasses"], p["simplifyMethod"], p["cleanup"], p["relativeWeld"], p["warn"], 0,
                       p["extrude"], p["scale"], p["minDepth"], p["minRadius"])


def warning_text(e, fmt, arg):
    """The line Warning() prints: %f takes the double in rdx, %s the string pointer ("(null)" when null)."""
    if "%f" in fmt:
        return fmt % struct.unpack("<d", struct.pack("<Q", arg))[0]
    if "%s" in fmt:
        return fmt % (e.cstr(arg) if arg else "(null)")
    return fmt


def sphere(R, n, r, o):
    pts = []
    for _ in range(n):
        v = [R.gauss(0, 1) for _ in range(3)]
        m = math.sqrt(sum(x * x for x in v))
        pts += [f32(o[k] + r * v[k] / m) for k in range(3)]
    return pts


def cylinder(sides, r, h, o):
    pts = []
    for i in range(sides):
        a_ = 2 * math.pi * i / sides
        for z in (0, h):
            pts += [f32(o[0] + r * math.cos(a_)), f32(o[1] + r * math.sin(a_)), f32(o[2] + z)]
    return pts


def param_cases():
    """(name, points, parameter overrides): big cylinders and spheres under each method and limits, extrusion of flat
    input, warnings."""
    R = random.Random(41)
    out = []
    big = [("cyl96", cylinder(96, 120, 64, (10, -20, 30))), ("cyl128", cylinder(128, 900, 1500, (-4000, 2000, 0))),
           ("sphere400", sphere(R, 400, 200, (50, 60, 70))), ("sphere1200", sphere(R, 1200, 32, (0, 0, 0)))]
    for name, pts in big:
        for m in range(3):
            out.append(("%s_m%d" % (name, m), pts, {"simplifyMethod": m}))
            out.append(("%s_m%d_lim" % (name, m), pts, {"simplifyMethod": m, "maxFaces": 24, "maxHalfEdges": 80,
                                                         "maxVertices": 20, "simplifyPasses": 2, "angle": 12.0}))
    flat = [f32(v) for i in range(5) for j in range(4) for v in (i * 16.0, j * 16.0, 64.0)]
    line = [f32(v) for i in range(6) for v in (i * 8.0 - 20, i * 4.0, 3.0)]
    for name, pts in (("flat", flat), ("line", line), ("point", [1.0, 2.0, 3.0, 1.0, 2.0, 3.0])):
        for ex in (0.5, 4.0):
            out.append(("%s_extrude%g" % (name, ex), pts, {"extrude": ex, "warn": 1}))
    out.append(("flat_extrude_m2", flat, {"extrude": 2.0, "simplifyMethod": 2, "maxFaces": 4}))
    out.append(("flat_extrude_tiny", flat, {"extrude": 1e-9, "warn": 1}))
    out.append(("sphere_bad_method", big[2][1], {"simplifyMethod": 3, "warn": 1}))
    out.append(("sphere_m2_fail", big[2][1], {"simplifyMethod": 2, "minEdge": 4.0, "angle": 1.0, "warn": 1}))
    out.append(("sphere_abs_weld", big[2][1], {"simplifyMethod": 1, "relativeWeld": 0, "minEdge": 2.0, "maxFaces": 40}))
    out.append(("sphere_nocleanup", big[2][1], {"simplifyMethod": 2, "cleanup": 0, "maxFaces": 40}))
    return out


def cases():
    out = [(n, p) for n, p, _, _ in clouds()]
    R = random.Random(23)
    for k, (s, o) in enumerate([(1, 0), (40, 0), (300, 2000), (3000, -500)]):  # boxes, faces nearly flat: merges
        pts = []
        for c in range(8):
            pts += [f32(o + s * ((c & 1) * 2 - 1) + R.uniform(-s, s) * 1e-5),
                    f32(o + s * ((c >> 1 & 1) * 2 - 1) + R.uniform(-s, s) * 1e-5),
                    f32(o + s * 0.5 * ((c >> 2) * 2 - 1) + R.uniform(-s, s) * 1e-5)]
        out.append(("noisy_box%d" % k, pts))
    for k, (sides, r, o) in enumerate([(24, 40, (0, 0, 0)), (48, 300, (-3000, 2500, 64)), (12, 8, (100, 100, 100))]):
        pts = []  # cylinders: quads and caps merged from triangles
        for i in range(sides):
            a_ = 2 * math.pi * i / sides
            for z in (0, r * 1.5):
                pts += [f32(o[0] + r * math.cos(a_)), f32(o[1] + r * math.sin(a_)), f32(o[2] + z)]
        out.append(("cyl%d" % k, pts))
    for k in range(3):  # small random blobs with big angles
        out.append(("blob%d" % k, [f32(R.uniform(-60, 60) + 512 * k) for _ in range(9 * 3)]))
    oct_ = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    out.append(("octahedron", [f32(v * 96 + 7) for p in oct_ for v in p]))
    out.append(("tetra_far", [f32(v) for v in (8000, 8000, 100, 8100, 8000, 100, 8000, 8100, 100, 8000, 8000, 300)]))
    return out


def all_cases():
    out = []
    for name, pts in cases():
        out.append((name, pts, {}))
        out += [("%s_m%d" % (name, m), pts, {"simplifyMethod": m}) for m in (1, 2)]
    return out + param_cases()


def run():
    e = RbEmu()
    res = []
    for name, pts, over in all_cases():
        e.reset()
        n = len(pts) // 3
        prm = dict(DEFAULTS, **over)
        out = e.malloc(0x40)
        e.u.mem_write(out, bytes(0x40))
        pp, pr = e.putf(pts), e.put(pack(prm))
        ok = e.call(HULL_BUILD, out, pp, n, pr) & 0xff
        d = {"error": e.i32(out), "ok": ok, "warnings": [warning_text(e, f, a) for f, a in e.warnings]}
        if ok:
            b = e.u64(e.u64(out + 0x10))
            d["hull"] = dump(e, b)
        res.append({"name": name, "points": pts, "params": prm, "out": d})
        print(name, n, "->", d["error"], d.get("hull") and len(d["hull"]["vertices"]), d["warnings"], file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

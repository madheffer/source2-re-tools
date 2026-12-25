"""hammer.dll 20261112's static overlay projection in unicorn, nothing of it mocked but the job system: vectors for
web/src/features/static-overlays/overlay-source.ts, polygon-clip.ts, overlay-uv.ts and overlay-projection.ts.
- per polygon: the ctor 0x180d1c8e0, 0x180d221a0 (points, texcoords, tint, blend), 0x180d22840 (normal, triangles),
  0x180d24e40(polygon, 0.125) (the snap), 0x180d24620 (the texcoords' whole tiles);
- 0x180d23ec0 ProjectPolygonsOntoTriangles; the thread pool's vf 0x98 runs the lambda 0x180d1cd10 at once. Out: positions,
  texcoords, tint, blend, per vertex (target triangle, weights), per triangle its polygon.

python tools/re/paint/overlay_emu.py   (writes web/src/features/static-overlays/overlay-projection.vectors.json;
floats as float32 bits)
"""
import json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import e, fresh, imp, u  # noqa: E402
from hammer_emu import f32  # noqa: E402

for d in e.pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports:
        if i.name == b"g_pThreadPool":
            POOL = i.address
        elif i.name == b"GetCurrentThreadId":
            imp(i.address, lambda uc: 7)
e.img = e.read(e.base, len(e.img))  # what fresh() puts back
# vf 0x98(pool, job, ...): mov rcx, [rdx + 8]; mov rax, 0x180d1cd10; jmp rax
RUN = e._stub(lambda uc: None)
CODE = b"\x48\x8b\x4a\x08\x48\xb8" + struct.pack("<Q", 0x180D1CD10) + b"\xff\xe0"

r = random.Random(41)
pick = lambda a, b: f32(r.uniform(a, b))


def turn(p, a, o):
    """p turned by the angles a (radians, about x then z) and moved to o."""
    x, y, z = p
    y, z = y * math.cos(a[0]) - z * math.sin(a[0]), y * math.sin(a[0]) + z * math.cos(a[0])
    x, y = x * math.cos(a[1]) - y * math.sin(a[1]), x * math.sin(a[1]) + y * math.cos(a[1])
    return [f32(x + o[0]), f32(y + o[1]), f32(z + o[2])]


def grid(n, s, bump, o):
    """2n^2 triangles facing up."""
    v = [[f32((x - n / 2) * s + o[0] + r.uniform(-4, 4)), f32((y - n / 2) * s + o[1] + r.uniform(-4, 4)), f32(o[2] + r.uniform(-bump, bump))] for y in range(n + 1) for x in range(n + 1)]
    out = []
    for y in range(n):
        for x in range(n):
            a = y * (n + 1) + x
            out += [[v[a], v[a + 1], v[a + n + 2]], [v[a], v[a + n + 2], v[a + n + 1]]]
    return out


def poly(loop, a, o, uv=0, paint=False):
    c = dict(pts=[turn([x, y, 0], a, o) for x, y in loop], uv=[[f32(x / 64 + uv + r.uniform(-.1, .1)), f32(y / 64 - uv + r.uniform(-.1, .1))] for x, y in loop])
    if paint:
        c["tint"], c["blend"] = ([[pick(0, 1) for _ in range(4)] for _ in loop] for _ in range(2))
    return c


QUAD = [(-40, -32), (40, -32), (44, 30), (-36, 34)]
TRI = [(-40, -30), (38, -28), (3, 41)]
PENTA = [(-30, -30), (30, -34), (48, 5), (2, 44), (-41, 11)]
ELL = [(-40, -40), (40, -40), (40, 0), (0, 0), (0, 40), (-40, 40)]
A, O = (0.13, 0.4), (1000.3, -2000.7, 24.6)
at = lambda x, y: (O[0] + x, O[1] + y, O[2])
ground = lambda n=5, s=30, b=9: grid(n, s, b, (O[0], O[1], O[2] - 14))
CASES = [
    dict(name="quad", polys=[poly(QUAD, A, O, 3)], tris=ground(), far=40, angle=90),
    dict(name="first polygon's centre", polys=[poly(QUAD, A, O), poly(TRI, (0.2, 0.1), at(80, 6)), poly(PENTA, (0, 0), at(3, 77))], tris=ground(6, 36), far=48, angle=60),
    dict(name="concave", polys=[poly(ELL, A, O, -2)], tris=ground(), far=32, angle=120),
    dict(name="paint", polys=[poly(PENTA, A, O, 1, True), poly(ELL, (0.1, 1.2), at(60, 40), 0, True)], tris=ground(), far=40, angle=90),
    dict(name="far cuts", polys=[poly(QUAD, (0.5, 0.2), O)], tris=ground(5, 30, 20), far=9, angle=90),
    dict(name="no far", polys=[poly(TRI, A, O)], tris=ground(4), far=0, angle=90),
    dict(name="back faces", polys=[poly(QUAD, A, O)], tris=[[t[0], t[2], t[1]] if i % 2 else t for i, t in enumerate(ground(4))], far=40, angle=20, back=True),
    dict(name="angle", polys=[poly(QUAD, (0.4, 0), O)], tris=ground(5, 24, 14), far=60, angle=35),
    dict(name="slivers", polys=[poly(QUAD, (0, 0), (0, 0, 8))], far=16, angle=90,
         tris=[[[f32(x) for x in p] for p in t] for t in (
             ((-40, -32, 0), (40, -32, 0), (44, 30, 0)), ((-60, -32, 0), (60, -32, 0), (0, -32.0001, 0)), ((40, -40, 0), (40, 40, 0), (39.9999, 0, 0)),
             ((-1e-3, 0, 0), (1e-3, 0, 0), (0, 1e-3, 0)), ((-300, -300, 0), (300, -300, 0), (0, 500, 0)))]),
    # 1365 triangles go to the clipper at a time: a concave polygon's parts come per batch
    dict(name="batches", polys=[poly(ELL, A, O)], tris=[None] * 1355 + ground(4), far=32, angle=90),
]
AWAY = [[9000.0, 0.0, 0.0], [9010.0, 0.0, 0.0], [9000.0, 10.0, 0.0]]
fl = lambda rows: e.putf(*[x for v in rows for x in v]) if rows else 0
bits = lambda p, n: list(struct.unpack("<%dI" % n, e.read(p, 4 * n))) if n else []


def vec(p, k):
    n, ptr = struct.unpack("<i4xQ", e.read(p, 16))
    return bits(ptr, n * k)


def run(c):
    fresh()
    u.mem_write(RUN, CODE)
    vt = e.put(struct.pack("<20Q", *[0] * 19, RUN))
    u.mem_write(POOL, struct.pack("<Q", e.put(struct.pack("<Q", e.put(struct.pack("<Q", vt))))))
    P = e.put(bytes(0x4A0 * len(c["polys"])))
    made = []
    for i, p in enumerate(c["polys"]):
        a = P + 0x4A0 * i
        e.call(0x180D1C8E0, [a])
        e.call(0x180D221A0, [a, fl(p["pts"]), fl(p["uv"]), fl(p.get("tint"))], [fl(p.get("blend")), len(p["pts"])])
        e.call(0x180D22840, [a])
        e.call(0x180D24E40, [a], xmm={1: 0.125})
        e.call(0x180D24620, [a])
        made.append(dict(normal=bits(a + 4, 3), pts=vec(a + 0x28, 3), uv=vec(a + 0x100, 2), tris=vec(a + 0x3C8, 1)))
    T = [t or AWAY for t in c["tris"]]
    tv = e.put(struct.pack("<i4xQii", 3 * len(T), fl([p for t in T for p in t]), 3 * len(T), 0))
    outs = [e.put(bytes(0x18)) for _ in range(6)]
    plane = e.put(bytes(16))
    e.call(0x180D23EC0, [0, 1 if c.get("back") else 0, 0, P], [len(c["polys"]), tv, *outs, plane], {0: c["far"], 2: c["angle"]})
    k = [vec(o, n) for o, n in zip(outs, (3, 2, 4, 4, 4, 1))]
    print(c["name"], len(k[0]) // 9, "triangles")
    return dict(name=c["name"], polys=c["polys"], tris=[t for t in c["tris"] if t], away=c["tris"].count(None), far=c["far"], angle=c["angle"], back=bool(c.get("back")),
                made=made, plane=bits(plane, 4), pos=k[0], uvs=k[1], tint=k[2], blend=k[3], weights=k[4], poly=k[5])


out = [run(c) for c in CASES]
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "static-overlays", "overlay-projection.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")

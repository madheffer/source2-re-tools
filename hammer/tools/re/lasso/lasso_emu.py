"""CLasso's depth raster and component tests (hammer.dll 20261112) run in unicorn: the expected values of
web/src/lib/lasso/lasso-depth.ts. Per case: the view camera (0x181422e20, 0x1814229b0 / 0x181422890, 0x181422850,
0x181423010), End 0x181425700 on the polygon, RasterizeTriangle 0x181426810 on random triangles, then TestPoint
0x181425f30, TestPolygon 0x181428ca0, TestSegment 0x1814280d0 and the box test 0x181425da0.
Usage: lasso_emu.py out.json [cases] [triangles] [tests]"""
import hashlib, json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lights"))
from hammer_emu import HammerEmu, f32, fbits  # noqa: E402
from rn_emu import STACK  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_GS_BASE, UC_X86_REG_RAX, UC_X86_REG_RCX  # noqa: E402

NEW, TEB = 0x1803d42e0, 0x7ffe_0000


def bits(b): return ["%08x" % x for x in struct.unpack("<%dI" % (len(b) // 4), b)]


class Lasso:
    def __init__(self):
        e = self.e = HammerEmu()

        def new(uc, addr, size, data):
            uc.reg_write(UC_X86_REG_RAX, e.malloc(uc.reg_read(UC_X86_REG_RCX), 64))
            e._ret(uc)
        e.u.hook_add(UC_HOOK_CODE, new, begin=NEW, end=NEW)
        e.u.mem_map(TEB, 0x1000)  # __chkstk reads the stack limit at gs:[0x10]
        e.u.mem_write(TEB + 0x10, struct.pack("<Q", STACK))
        e.u.reg_write(UC_X86_REG_GS_BASE, TEB)

    def begin(self, c):
        e = self.e
        e.fresh()
        C = self.C = e.malloc(0x600, 64)
        e.u.mem_write(C, bytes(0x600))
        e.u.mem_write(C + 0xc, struct.pack("<12f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0))
        e.u.mem_write(C + 0x44, struct.pack("<f", 1))
        e.u.mem_write(C + 0x50 + 0x170, struct.pack("<4f", -1, -1, 1, 1))
        e.call(0x181422e20, [C, 0, 0], xmm={1: c["W"], 2: c["H"]})
        if c["fov"] is None:
            e.call(0x181422890, [C], xmm={1: c["scale"], 2: c["near"], 3: c["far"]})
        else:
            e.call(0x1814229b0, [C], xmm={1: c["fov"], 2: c["near"], 3: c["far"]})
        e.u.mem_write(C, struct.pack("<3f", c["angles"][1], c["angles"][0], c["angles"][2]))
        e.call(0x181423010, [C])
        e.call(0x181422850, [C, e.putf(*c["pos"])])
        n = len(c["pts"]) // 2
        L = self.L = e.malloc(0x100, 64)
        e.u.mem_write(L, bytes(0x100))
        stub = e.put(b"\x48\xb8" + struct.pack("<Q", C) + b"\xc3")
        view = e.put(struct.pack("<Q", e.put(struct.pack("<7Q", *[stub] * 7))))
        e.u.mem_write(L, struct.pack("<i", 1))
        e.u.mem_write(L + 8, struct.pack("<iiQii", n, 0, e.put(struct.pack("<%di" % (2 * n), *c["pts"])), n, 0))
        e.u.mem_write(L + 0x20, struct.pack("<iiQii", n, 0, e.put(bytes(0x18 * n)), n, 0))
        e.u.mem_write(L + 0x38, struct.pack("<Q", view))
        e.call(0x181425700, [L])
        x0, y0, w, h = struct.unpack("<4i", e.read(L + 0x40, 16))
        return dict(box=[x0, y0, w, h], m=bits(e.read(L + 0x64, 64)), cam=bits(e.read(L + 0x58, 12)))

    def ret(self): return self.e.u.reg_read(UC_X86_REG_RAX) & 0xff

    def buffer(self, w, h):
        p = struct.unpack("<Q", self.e.read(self.L + 0xa8, 8))[0]
        return self.e.read(p, 4 * w * h)


def main(out, cases=12, ntri=24, ntest=30):
    rnd = random.Random(int(os.environ.get("SEED", "26")))
    l, res = Lasso(), []
    for k in range(cases):
        W, H = rnd.choice([(120, 90), (100, 160), (64, 64)])
        ortho = k % 4 == 3
        far = rnd.choice([16384.0, 25000.0])
        x0, y0, x1, y1 = rnd.randint(1, 20), rnd.randint(1, 20), rnd.randint(35, W - 2), rnd.randint(35, H - 2)
        pts = [x0, y0, x0, y1, x1, y1, x1, y0]
        if k % 3 == 1:
            pts = [v for _ in range(rnd.randint(5, 11)) for v in (rnd.randint(1, W - 2), rnd.randint(1, H - 2))]
        c = dict(W=W, H=H, fov=None if ortho else rnd.choice([90.0, 60.0, 74.5]), scale=0.25, near=10.0, far=far,
                 angles=[f32(rnd.uniform(-50, 50)), f32(rnd.uniform(0, 360)), 0.0],
                 pos=[f32(rnd.uniform(-900, 900)) for _ in range(3)], pts=pts)
        r = l.begin(c)
        e = l.e
        fwd, left, up = axes(c["angles"])

        def point(spread=1.0):
            d = rnd.uniform(-20, 600) if rnd.random() < 0.9 else rnd.uniform(-300, far * 1.2)
            s = rnd.uniform(-1, 1) * spread * max(abs(d), 60), rnd.uniform(-1, 1) * spread * max(abs(d), 60)
            return [f32(c["pos"][i] + fwd[i] * d + left[i] * s[0] + up[i] * s[1]) for i in range(3)]

        def near(p, s): return [f32(v + rnd.uniform(-s, s)) for v in p]
        tris = []
        for _ in range(ntri):
            a = point()
            t = [a, near(a, 220), near(a, 220)] if rnd.random() < 0.8 else [point(), point(), point()]
            e.call(0x181426810, [l.L, e.putf(*[v for p in t for v in p]), 3])
            tris.append(t)
        w, h = r["box"][2:]
        buf = l.buffer(w, h)
        r["filled"] = sum(1 for v in struct.unpack("<%df" % (w * h), buf) if v)
        r["buffer"] = hashlib.sha256(buf).hexdigest()[:32]
        tests = []
        for i in range(ntest):
            occ = rnd.randint(0, 1)
            p = point(0.7)
            if i % 3 == 0:  # on a rasterized triangle: the bias decides
                t, u, v = rnd.choice(tris), rnd.random(), rnd.random()
                p = [f32(t[0][j] + (t[1][j] - t[0][j]) * u * (1 - v) + (t[2][j] - t[0][j]) * u * v) for j in range(3)]
            e.call(0x181425f30, [l.L, e.putf(*p), occ])
            tests.append(dict(k="p", p=[p], occ=occ, r=l.ret()))
            fully = rnd.randint(0, 1)
            s = [p, near(p, 60)]
            e.call(0x1814280d0, [l.L, e.putf(*s[0]), e.putf(*s[1]), fully], stack=[occ])
            tests.append(dict(k="s", p=s, occ=occ, fully=fully, r=l.ret()))
            n = rnd.randint(3, 6)
            q = [[f32(p[j] + 50 * (left[j] * a + up[j] * b)) for j in range(3)] for a, b in ring(rnd, n)]
            cull = rnd.randint(0, 1)
            e.call(0x181428ca0, [l.L, e.putf(*[v for x in q for v in x]), n, cull], stack=[fully, occ])
            tests.append(dict(k="f", p=q, occ=occ, fully=fully, cull=cull, r=l.ret()))
            lo = near(p, 30)
            hi = [f32(v + rnd.uniform(1, 80)) for v in lo]
            e.call(0x181425da0, [l.L, e.putf(*lo), e.putf(*hi), 0])
            tests.append(dict(k="b", p=[lo, hi], r=l.ret()))
        res.append(dict(c, **r, tris=tris, tests=tests))
        print(k, r["box"], "filled", r["filled"], {t: sum(x["r"] for x in tests if x["k"] == t) for t in "psfb"})
    json.dump(res, open(out, "w"), separators=(",", ":"))


def ring(rnd, n):
    import math
    a0 = rnd.uniform(0, 6.28)
    s = rnd.choice([1, -1])
    return [(rnd.uniform(0.4, 1) * math.cos(a0 + s * 6.2831853 * i / n), rnd.uniform(0.4, 1) * math.sin(a0 + s * 6.2831853 * i / n)) for i in range(n)]


def axes(a):
    import math
    p, y = math.radians(a[0]), math.radians(a[1])
    cp, sp, cy, sy = math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return [cp * cy, cp * sy, -sp], [-sy, cy, 0.0], [sp * cy, sp * sy, cp]


if __name__ == "__main__":
    main(sys.argv[1], *[int(x) for x in sys.argv[2:]])

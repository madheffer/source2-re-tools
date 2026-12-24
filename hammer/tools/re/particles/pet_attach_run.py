"""Where attached control points go, a model's own bounds and volume, a bone on its parent and an attachment of several bones, by the dlls'
own code run natively (it only computes; Windows only): pet_20261124.dll 0x1803e9700, 0x1800ba660 (+ 0x1800ba520), 0x1800ab2b0, 0x1800bb6b0;
particles_20261124.dll 0x18037d870. Replaced: the dynamic cast 0x180465dc0 (its argument) and the attachments' update 0x1803c69f0 (nothing).
Several bones with their turns need the average of the turns (0x1800aa950, the code of particles 0x1803605b0; its logarithms are
imports): of those only the ones without a turn run. For pet-attach-dll.test.ts.

    python pet_attach_run.py <out.json> [cases] [seed]   (HAMMER_BINARIES = the folder of the dlls)"""
import ctypes, json, os, random, struct, sys

k = ctypes.WinDLL("kernel32"); k.LoadLibraryExW.restype = ctypes.c_void_p; k.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
k.VirtualAlloc.restype = ctypes.c_void_p; k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
k.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_void_p]
load = lambda n: k.LoadLibraryExW(os.path.abspath(os.path.join(os.environ["HAMMER_BINARIES"], n)), None, 1)  # DONT_RESOLVE_DLL_REFERENCES
pet, par = load("pet_20261124.dll"), load("particles_20261124.dll")
def poke(at, b): k.VirtualProtect(at, len(b), 0x40, ctypes.byref(ctypes.c_uint32())); ctypes.memmove(at, b, len(b))
poke(pet + 0x465dc0, b"\x48\x89\xc8\xc3"); poke(pet + 0x3c69f0, b"\xc3")
poke(pet + 0x8713f0, struct.pack("<8f", 0, 0, 0, 1, 0, 0, 0, 1)); poke(pet + 0xa01ff0, struct.pack("<4f", 0, 0, 0, 1))  # what its start-up writes: identities
P, I, F = ctypes.c_void_p, ctypes.c_int, ctypes.CFUNCTYPE
place = F(ctypes.c_bool, P, P, P, I, P)(pet + 0x3e9700); own = F(None, P, P, P)(pet + 0xba660); info = F(None, P, P, P)(pet + 0xba520)
blend = F(None, I, P, P, P, P, P, P, P, ctypes.c_byte)(pet + 0xbb6b0); volume = F(ctypes.c_float, P)(par + 0x37d870)
code = k.VirtualAlloc(None, 4096, 0x3000, 0x40)
body = (b"\x53\x48\x89\xd3\x48\x83\xec\x20\x0f\x10\x01\x0f\x10\x49\x10\x0f\x10\x51\x20\x0f\x10\x59\x30\x48\xb8" + struct.pack("<Q", pet + 0xab2b0)
        + b"\xff\xd0\x0f\x11\x03\x0f\x11\x4b\x10\x48\x83\xc4\x20\x5b\xc3")  # xmm0..3 from [rcx], the call, xmm0 and xmm1 to [rdx]
ctypes.memmove(code, body, len(body)); on = F(None, P, P)(code)

keep = []
def mem(b, n=0):
    raw = ctypes.create_string_buffer(max(len(b), n) + 16); at = (ctypes.addressof(raw) + 15) & ~15
    ctypes.memmove(at, b, len(b)); keep.append(raw); return at
fl = lambda v: struct.pack("<%df" % len(v), *v)
rd = lambda at, n: list(struct.unpack("<%df" % n, ctypes.string_at(at, 4 * n)))
vec = lambda items: struct.pack("<IIQ", len(items), max(1, len(items)), mem(b"".join(items) or b"\0"))

random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 1); R = random; f = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
u = lambda s=60: f(R.uniform(-s, s)); v3 = lambda s=60: [u(s) for _ in range(3)]
def quat():
    if R.random() < .15: return [0.0, 0.0, 0.0, 1.0]
    q = [R.gauss(0, 1) for _ in range(4)]; n = sum(x * x for x in q) ** .5; return [f(x / n) for x in q]
def matrix(scaled=True):
    if R.random() < .2: return [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    x, y, z, w = quat(); s = R.choice([1, 1, R.uniform(.3, 2)]) if scaled else 1; p = v3()
    return [f(c) for c in ((1 - 2 * (y * y + z * z)) * s, 2 * (x * y - w * z) * s, 2 * (x * z + w * y) * s, p[0], 2 * (x * y + w * z) * s, (1 - 2 * (x * x + z * z)) * s, 2 * (y * z - w * x) * s, p[1],
                           2 * (x * z - w * y) * s, 2 * (y * z + w * x) * s, (1 - 2 * (x * x + y * y)) * s, p[2])]
xf = lambda: [*v3(), R.choice([1.0, 1.0, f(R.uniform(.3, 2))]), *quat()]
def box(): a, b = v3(), v3(); return [min(p, q) for p, q in zip(a, b)] + [max(p, q) for p, q in zip(a, b)]
some = lambda n, make: [make() for _ in range(R.choice([0, 0, 1, 1, 2, n]))]
def part(): return dict(spheres=some(7, lambda: [*v3(), f(R.uniform(0, 20))]), capsules=some(6, lambda: [*v3(), *v3(), f(R.uniform(0, 20))]), meshes=some(3, box), compounds=some(3, box),
                        hulls=some(6, lambda: dict(volume=f(R.uniform(0, 9999)), pos=[c for _ in range(R.randint(4, 11)) for c in v3()])))
def part_at(p):
    hull = lambda h: (b"\0" * 0x80 + fl([h["volume"]]) + b"\0" * 4 + vec([fl(h["pos"][i:i + 3]) for i in range(0, len(h["pos"]), 3)])).ljust(0x110, b"\0")
    lists = [[b"\0" * 0x18 + fl(s) for s in p["spheres"]], [(b"\0" * 0x18 + fl(c)).ljust(0x38, b"\0") for c in p["capsules"]], [hull(h) for h in p["hulls"]],
             [(b"\0" * 0x18 + fl(m)).ljust(0xd8, b"\0") for m in p["meshes"]], [(b"\0" * 0x148 + fl(c)).ljust(0x178, b"\0") for c in p["compounds"]]]
    return mem(b"\0" * 8 + b"".join(vec(l) for l in lists), 0x100)
def model_at(parts, poses, view, hull):
    a = mem(b"\0" * 0x58 + vec([fl(m) for m in poses]) + b"\0" * 0x10 + struct.pack("<IIQ", len(parts), 1, mem(struct.pack("<%dQ" % max(1, len(parts)), *([part_at(p) for p in parts] or [0])))), 0x100) if parts is not None else 0
    return mem((b"\0" * 0x18 + fl(hull) + fl(view)).ljust(0xd0, b"\0") + struct.pack("<Q", a), 0x400)

n = int(sys.argv[2]) if len(sys.argv) > 2 else 60; out = dict(places=[], bounds=[], bones=[], blends=[])
for _ in range(n):
    keep.clear(); parts = None if R.random() < .2 else [part() for _ in range(R.randint(0, 3))]
    poses = [matrix() for _ in parts[:R.randint(0, 3)]] if parts else []; view, hull = R.choice([[0.0] * 6, box()]), box(); m = model_at(parts, poses, view, hull)
    b = mem(b"", 32); own(m, b, b + 16)
    if rd(b, 3) + rd(b + 16, 3) == [0.0] * 6: info(m, b, b + 16)
    bounds = dict(parts=parts, poses=poses, view=view, hull=hull, out=rd(b, 3) + rd(b + 16, 3), volume=volume(m)); out["bounds"].append(bounds)
    for t in range(16):
        if t in (2, 8): continue
        node, offset, at = matrix(), matrix(False), None if R.random() < .3 else xf(); wrap = mem(struct.pack("<Q", m) + b"\0" * 24 + struct.pack("<I", 1), 0x40)
        inst = mem((b"\0" * 0x368 + struct.pack("<IIQ", 1, 1, mem(fl(at or xf())))), 0x400); nd = mem(b"\0" * 0x60 + fl(node) + b"\0" * 0x18 + struct.pack("<QQ", inst, wrap), 0x200)
        entry = mem(struct.pack("<hhiB", 0, 0, t, 0 if at is None else 1).ljust(0x1c, b"\0") + fl(offset) + b"\0" * 4 + struct.pack("<Q", nd), 0x80); o = mem(b"", 64)
        out["places"].append(dict(type=t, node=node, offset=offset, at=at, box=bounds["out"], out=rd(o, 12) if place(0, 0, entry, 0, o) else None))
    a, c = xf(), xf(); o = mem(b"", 32); on(mem(fl(a[:4] + a[4:] + c)), o); out["bones"].append(dict(up=a, own=c, out=rd(o, 8)))
    flat = R.random() < .4; i = R.randint(1, 4) if flat else 1; bones = [xf() for _ in range(5)]; root = xf(); ix = [R.choice([-2, -1, 0, 1, 2, 3, 4]) for _ in range(i)]; w = [f(R.uniform(0, 1)) for _ in range(i)]; ofs, turns = [v3() for _ in range(i)], [quat() for _ in range(i)]
    o = mem(b"", 32); blend(i, mem(struct.pack("<%di" % i, *ix)), mem(fl(w)), mem(fl(sum(ofs, []))), mem(fl(sum(turns, []))), mem(fl(sum(bones, []))), mem(fl(root)), o, flat)
    out["blends"].append(dict(ix=ix, w=w, offsets=ofs, turns=turns, bones=bones, root=root, flat=flat, out=rd(o, 8)))
json.dump(out, open(sys.argv[1], "w"), separators=(",", ":")); print({q: len(v) for q, v in out.items()})

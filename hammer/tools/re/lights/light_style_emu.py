"""hammer.dll 20261112 light-style math in unicorn: the expected outputs of web/src/lib/curve/piecewise-curve.ts and
web/src/lib/lights/light-style.ts.

- FUN_180c12740(curve): normalize (FUN_180c118f0) + slopes from the tangent modes.
- FUN_180c117a0(curve, t): the curve's value.
- FUN_180c13900(gradient, out, f): the gradient's RGBA (FUN_180c13e60 lerp).
- FUN_18009a0a0(style, out, t): the style colour (V_powf / ceilf from tier0 / ucrtbase).

Curve layout: +0 count, +8 keys {x, y, slope in, slope out}, +0x10 alloc, +0x18 tangent count, +0x20 tangents
{in, out}, +0x28 alloc, +0x30 domain mins (x, y), +0x38 maxs. Style: +0x10 curve, +0x50 gradient {count, +8 stops}.

python tools/re/lights/light_style_emu.py   (writes both vectors files)
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hammer_emu import HammerEmu, f32  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def bits(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def put_curve(emu, at, keys, tans, mins, maxs):
    """writes a curve at `at` (0x40 bytes) with its arrays on the heap"""
    n = len(keys)
    kp = emu.put(b"".join(struct.pack("<4f", *k) for k in keys) or b"\0" * 16)
    tp = emu.put(b"".join(struct.pack("<2i", *t) for t in tans) or b"\0" * 8)
    emu.u.mem_write(at, struct.pack("<IIQIIIIQIIffff", n, 0, kp, n, 0, n, 0, tp, n, 0, *mins, *maxs))


def read_keys(emu, at):
    n = struct.unpack("<I", emu.u.mem_read(at, 4))[0]
    kp = struct.unpack("<Q", emu.u.mem_read(at + 8, 8))[0]
    return [list(struct.unpack("<4f", emu.u.mem_read(kp + 16 * i, 16))) for i in range(n)]


def rnd_curve(r):
    n = r.choice([0, 1, 2, 2, 3, 4, 5, 7])
    xs = sorted(bits(r.uniform(-2, 3)) for _ in range(n))
    if n > 2 and r.random() < 0.3:
        xs[1] = xs[0]  # a repeated x: normalize pushes it on
    if n > 3 and r.random() < 0.2:
        xs[2], xs[3] = xs[3], xs[2]
    keys = [[x, bits(r.uniform(-1.5, 2.5)), bits(r.uniform(-3, 3)), bits(r.uniform(-3, 3))] for x in xs]
    tans = [[r.randrange(6), r.randrange(6)] for _ in range(n)]
    if r.random() < 0.3:
        mins, maxs = [0.0, 0.0], [1.0, 1.0]
    else:
        a, b = sorted([bits(r.uniform(-2, 1)), bits(r.uniform(0, 4))])
        c, d = sorted([bits(r.uniform(-2, 0.5)), bits(r.uniform(0.5, 3))])
        mins, maxs = [a, c], [b, d]
    return keys, tans, mins, maxs


def rnd_grad(r):
    n = r.choice([0, 1, 2, 3, 4, 6])
    ps = sorted(bits(r.random()) for _ in range(n))
    if n > 1 and r.random() < 0.3:
        ps[1] = ps[0]
    if n > 2 and r.random() < 0.2:
        ps[2] = bits(ps[1] + 4e-6)
    return [[p, r.getrandbits(32)] for p in ps]


def main():
    emu = HammerEmu()
    r = random.Random(1234)
    curves = []
    for _ in range(300):
        keys, tans, mins, maxs = rnd_curve(r)
        emu.fresh()
        c = emu.put(b"\0" * 0x40)
        put_curve(emu, c, keys, tans, mins, maxs)
        emu.call(0x180c12740, (c,))
        out = read_keys(emu, c)
        ts = [bits(r.uniform(-3, 4)) for _ in range(6)] + [k[0] for k in out[:3]]
        vals = []
        for t in ts:
            emu.call(0x180c117a0, (c,), xmm={1: t})
            vals.append(emu.xmm0f())
        curves.append({"keys": keys, "tangents": tans, "min": mins, "max": maxs, "out": out, "t": ts, "v": vals})
    grads = []
    for _ in range(200):
        stops = rnd_grad(r)
        emu.fresh()
        sp = emu.put(b"".join(struct.pack("<fI", p, c) for p, c in stops) or b"\0" * 8)
        g = emu.put(struct.pack("<IIQII", len(stops), 0, sp, len(stops), 0))
        o = emu.put(b"\0" * 8)
        fs = [bits(r.uniform(-0.2, 1.2)) for _ in range(5)] + [p for p, _ in stops[:3]]
        res = []
        for fv in fs:
            emu.call(0x180c13900, (g, o), xmm={2: fv})
            res.append(struct.unpack("<I", emu.u.mem_read(o, 4))[0])
        grads.append({"stops": stops, "f": fs, "rgba": res})
    styles = []
    for _ in range(200):
        keys, tans, mins, maxs = rnd_curve(r)
        stops = rnd_grad(r)
        emu.fresh()
        s = emu.put(b"\0" * 0x88)
        put_curve(emu, s + 0x10, keys, tans, mins, maxs)
        emu.call(0x180c12740, (s + 0x10,))
        out = read_keys(emu, s + 0x10)
        sp = emu.put(b"".join(struct.pack("<fI", p, c) for p, c in stops) or b"\0" * 8)
        emu.u.mem_write(s + 0x50, struct.pack("<IIQII", len(stops), 0, sp, len(stops), 0))
        o = emu.put(b"\0" * 16)
        ts = [bits(r.uniform(-20, 60)) for _ in range(6)] + [bits(r.uniform(0, 1e5))]
        res = []
        for t in ts:
            emu.call(0x18009a0a0, (s, o), xmm={2: t})
            res.append(list(struct.unpack("<3f", emu.u.mem_read(o, 12))))
        styles.append({"keys": out, "tangents": tans, "min": mins, "max": maxs, "stops": stops, "t": ts, "rgb": res})
    with open(os.path.join(ROOT, "web/src/lib/curve/piecewise-curve.vectors.json"), "w") as fh:
        json.dump({"source": "hammer_20261112 FUN_180c12740 / FUN_180c117a0 (tools/re/lights/light_style_emu.py)", "curves": curves}, fh)
    with open(os.path.join(ROOT, "web/src/lib/lights/light-style.vectors.json"), "w") as fh:
        json.dump({"source": "hammer_20261112 FUN_180c13900 / FUN_18009a0a0 (tools/re/lights/light_style_emu.py)", "gradients": grads, "styles": styles}, fh)
    print(len(curves), len(grads), len(styles))


if __name__ == "__main__":
    main()

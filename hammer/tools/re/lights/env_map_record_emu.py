"""scenesystem.dll 20261124 0x1801b0fb0 (the GPU record of an environment map) and 0x1801c78e0 (its place in the list) run
in unicorn: the expected outputs of web/src/lib/lights/env-map-record.ts.

The scene object holds what client.dll 0x180230d50 writes (+0x30 the transform, +0x280 type, +0x284 radius, +0x288 / +0x294
the box, +0x2b0 the array index, +0x2b8 / +0x2bc the fades, +0x2cc flags, +0x2d0 the normalization); the render device is a
stub whose vf 0x650 (the texture's index) returns 0, the light binner's mode (+0xe490) 1: the layer is then the object's.

python tools/re/lights/env_map_record_emu.py > web/src/lib/lights/env-map-record.vectors.json
"""
import json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402
f32 = rn_emu.f32


def matrix(p, y, r, o):
    p, y, r = [math.radians(a) for a in (p, y, r)]
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    return [f32(x) for x in (cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy, o[0],
                             cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy, o[1],
                             -sp, sr * cp, cr * cp, o[2])]


class E(rn_emu.Emu):
    def __init__(self):
        super().__init__("scenesystem_20261124.dll", rsqrt=rn_emu.amd_rsqrt())

    def world(self):
        self.reset()
        zero = self.put(b"\x33\xc0\xc3")  # xor eax, eax; ret
        self.u.mem_protect(rn_emu.HEAP, rn_emu.HEAP_SZ)
        vt = self.put(struct.pack("<Q", zero) * 0x100)
        dev = self.put(struct.pack("<Q", vt))
        cvar = self.put(bytes(0x100))
        for g, v in ((0x180897b90, dev), (0x180923b48, cvar), (0x180923c98, cvar)):
            self.u.mem_write(g, struct.pack("<Q", v))

    def object(self, c):
        o = bytearray(0x300)
        struct.pack_into("<12f", o, 0x30, *c["t"])
        struct.pack_into("<if", o, 0x280, 1 if c["box"] else 0, c["radius"])
        struct.pack_into("<6f", o, 0x288, *c["mins"], *c["maxs"])
        struct.pack_into("<3f", o, 0x2a0, 1, 1, 1)
        struct.pack_into("<i", o, 0x2b0, c["layer"])
        struct.pack_into("<4f", o, 0x2b8, c["fade"], *c["fades"])
        rot = [f32(x) for i, x in enumerate(c["t"]) if i % 4 != 3] != [1, 0, 0, 0, 1, 0, 0, 0, 1]
        o[0x2cc] = 1 if rot else 0
        struct.pack_into("<4f", o, 0x2d0, *c["normalization"])
        return self.put(o)

    def record(self, c):
        self.world()
        obj = self.object(c)
        lst = self.put(struct.pack("<Q", obj) + bytes(0x88))
        b = bytearray(0xf000)
        struct.pack_into("<Q", b, 0xe3f0, lst)
        struct.pack_into("<i", b, 0xe490, 1)
        binner = self.put(b)
        ctx = self.put(struct.pack("<QBxxxfQ", binner, 0, f32(0.1), 0))
        out = self.put(bytes(0x90))
        self.call(0x1801b0fb0, (ctx, out, 0))
        return list(struct.unpack("<36I", self.read(out, 0x90)))

    def order(self, items):
        """items (level, volume): the insertion order's indices in the list's order"""
        self.world()
        vec = self.put(struct.pack("<iiQii", 0, 0, self.malloc(0x90 * 64), 64, 0))
        for i, (level, vol) in enumerate(items):
            e = bytearray(0x90)
            struct.pack_into("<Q", e, 0, 0x1000 + i)
            struct.pack_into("<i", e, 0x80, level)
            struct.pack_into("<f", e, 0x88, vol)
            self.call(0x1801c78e0, (vec, self.put(e)))
        p = struct.unpack("<Q", self.read(vec + 8, 8))[0]
        return [struct.unpack("<Q", self.read(p + 0x90 * i, 8))[0] - 0x1000 for i in range(len(items))]


def main():
    emu, r = E(), random.Random(7)
    recs = []
    for k in range(24):
        ang = (0, 0, 0) if k % 4 == 0 else (0, 90, 0) if k % 4 == 1 else [r.uniform(-180, 180) for _ in range(3)]
        t = matrix(*ang, [r.uniform(-4000, 4000) for _ in range(3)])
        if k == 23:
            t = [f32(x * 1.5) if i % 4 != 3 else x for i, x in enumerate(t)]
        c = {"t": t, "box": k % 3 != 0, "radius": f32(r.choice([0, 256, 512, r.uniform(1, 3000)])),
             "mins": [f32(-r.uniform(1, 900)) for _ in range(3)], "maxs": [f32(r.uniform(1, 900)) for _ in range(3)],
             "fade": f32(r.choice([0, 256, r.uniform(0, 100)])), "fades": [f32(r.choice([0, 16, r.uniform(0, 60)])) for _ in range(3)],
             "level": 0, "layer": k * 3, "normalization": [f32(r.uniform(-1, 1)) for _ in range(4)]}
        recs.append({"in": c, "out": emu.record(c)})
    orders = []
    for _ in range(8):
        items = [(r.randint(-1, 2), f32(r.choice([100, 200, r.uniform(1, 1e7)]))) for _ in range(r.randint(2, 14))]
        orders.append({"in": items, "out": emu.order(items)})
    print(json.dumps({"records": recs, "orders": orders}))


if __name__ == "__main__":
    main()

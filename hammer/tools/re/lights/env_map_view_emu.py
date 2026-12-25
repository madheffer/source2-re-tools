"""scenesystem.dll 20261124 0x18004c390 (how large an object's bounds are on the screen) and the part of 0x1801a9410 that
leaves out a view's surplus environment maps (0x1801a9740..0x1801a988b), run in unicorn with this processor's rsqrtss: the
expected outputs of screenSize / largest in web/src/lib/lights/env-map-record.ts.

python tools/re/lights/env_map_view_emu.py > web/src/lib/lights/env-map-view.vectors.json
"""
import json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R15, UC_X86_REG_RBP, UC_X86_REG_RBX,  # noqa: E402
                               UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_RSP)
f32 = rn_emu.f32


class E(rn_emu.Emu):
    def __init__(self):
        super().__init__("scenesystem_20261124.dll", rsqrt=rn_emu.amd_rsqrt())

    def size(self, eye, scale, center, radius):
        self.reset()
        fr = bytearray(0x420)
        struct.pack_into("<3f", fr, 0, *eye)
        struct.pack_into("<f", fr, 0x18, 90)
        struct.pack_into("<f", fr, 0x410, scale)
        self.call(0x18004c390, (self.put(fr), self.putf(*center)), xmm={2: radius})
        return self.xmm0f()

    def kept(self, sizes, most):
        self.reset()
        n, words = len(sizes), (len(sizes) + 31) // 32
        lst = bytearray(0x128 * n)
        for i, s in enumerate(sizes):
            struct.pack_into("<f", lst, 0x128 * i + 0x124, s)
        bits = self.put(b"".join(struct.pack("<I", (1 << min(32, n - 32 * w)) - 1) for w in range(words)))
        view = self.put(bytes(0xf000))
        self.u.mem_write(view + 0xe498, struct.pack("<iiQ", n, words, bits))
        self.u.mem_write(view + 0xe4e8, struct.pack("<Q", self.put(lst)))
        order, frame, sp = self.malloc(4 * n + 64), self.put(bytes(0x3700)), rn_emu.STACK + rn_emu.STACK_SZ - 0x10000
        self.u.mem_write(frame + 0x3690, struct.pack("<i", most))
        self.u.mem_write(sp + 0x38, struct.pack("<Qii", order, n, 0))
        for r, v in ((UC_X86_REG_RDI, view), (UC_X86_REG_R15, 0), (UC_X86_REG_RSI, 0), (UC_X86_REG_R13, 0), (UC_X86_REG_RBX, order),
                     (UC_X86_REG_R12, n), (UC_X86_REG_RBP, frame), (UC_X86_REG_RSP, sp)):
            self.u.reg_write(r, v)
        self.u.emu_start(0x1801a9740, 0x1801a988b)
        left = struct.unpack("<%dI" % words, self.read(bits, 4 * words))
        return [i for i in range(n) if left[i // 32] >> (i % 32) & 1]


def main():
    emu, r = E(), random.Random(11)
    sizes = []
    for k in range(40):
        eye = [f32(r.uniform(-3000, 3000)) for _ in range(3)]
        mins = [float(r.randint(-4000, 3000)) for _ in range(3)]
        maxs = [m + r.randint(1, 60 if k % 2 else 3000) for m in mins]
        scale = f32(r.uniform(0.4, 2.5))
        d = [f32(b - a) for a, b in zip(mins, maxs)]
        radius = f32(f32(math.sqrt(f32(f32(f32(d[0] * d[0]) + f32(d[1] * d[1])) + f32(d[2] * d[2])))) * 0.5)
        center = [f32(f32(a + b) * 0.5) for a, b in zip(mins, maxs)]
        sizes.append({"mins": mins, "maxs": maxs, "eye": eye, "scale": scale, "out": emu.size(eye, scale, center, radius)})
    kept = []
    for k in range(12):
        n = r.randint(5, 90)
        s = [f32(r.choice([1, 0.5, 0.25, r.random()])) for _ in range(n)]
        m = r.randint(1, n - 1)
        kept.append({"sizes": s, "max": m, "out": emu.kept(s, m)})
    print(json.dumps({"sizes": sizes, "kept": kept}))


if __name__ == "__main__":
    main()

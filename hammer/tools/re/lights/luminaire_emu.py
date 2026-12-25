"""The luminaires of barn lights, run in unicorn: the expected outputs of web/src/lib/lights/luminaire.ts.

hammer.dll 20261112: 0x180c2dd60 (rectangle), 0x180c2db90 (disk), 0x180c2e0e0 (sphere), 0x180c2e150 (tube) on a description with the
given apex, D and identity rotation, and 0x180c2fa70 (a light_barn's size). scenesystem 20261124: the GPU writer 0x1801b14b0 with that
description (it calls 0x1804a65f0) and a transform; the record's +0xcc and +0x140..+0x18f are dumped. The DLLs' own vector constants,
which their start-up code writes (0x180058a00 / 0x180058a60; 0x180013a70), are put in place.

python tools/re/lights/luminaire_emu.py > web/src/lib/lights/luminaire.vectors.json
"""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hammer_emu import HammerEmu, f32  # noqa: E402
from light_desc_emu import SunEmu  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RAX  # noqa: E402


class SceneEmu(SunEmu):
    def _unhandled(self, name):
        if "GetCurrentThreadId" in name or "ThreadAtomicNotifyOne" in name:
            def f(uc):
                uc.reg_write(UC_X86_REG_RAX, 0)
                self._ret(uc)
            return f
        return super()._unhandled(name)


def identity():
    return [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]


def transform(rnd):
    p, y, r = (rnd.uniform(-math.pi, math.pi) for _ in range(3))
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    o = [rnd.uniform(-2000, 2000) for _ in range(3)]
    return [f32(x) for x in (cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy, o[0],
                             cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy, o[1], -sp, sr * cp, cr * cp, o[2])]


def main():
    h, s = HammerEmu(), SceneEmu()
    rnd = random.Random(31)
    out, sizes = [], []
    kinds = [("rect", 0x180c2dd60, 0), ("disk", 0x180c2db90, 0), ("sphere", 0x180c2e0e0, 0), ("tube", 0x180c2e150, 0), ("capped", 0x180c2e150, 1)]
    for i in range(60):
        kind, fn, caps = kinds[i % 5]
        direction = i % 4 == 3 and kind in ("rect", "disk")
        apex = [f32(x) for x in ((-1.0, 0.0, 0.0) if direction else (0.0, 0.0, 0.0) if i % 2 else (-16.0, rnd.uniform(-4, 4), rnd.uniform(-4, 4)))]
        D = 0.0 if direction else 1.0 if i % 2 else f32(sum(x * x for x in apex))
        x, y = f32(rnd.uniform(1, 40)), f32(rnd.uniform(1, 40))
        if i % 10 >= 8:
            x, y = 1.0, 1.0
        h.fresh()
        h.u.mem_write(0x18251ce00, struct.pack("<4f", 1, 0, 0, 0))
        h.u.mem_write(0x18251ce50, struct.pack("<4f", 0, 0, 1, 0))
        d = [0.0] * 75
        d[0:16] = identity()
        d[16:32] = identity()
        d[36:40] = apex + [D]
        d[52:56] = [0.0, 0.0, 0.0, 1.0]
        desc = h.put(struct.pack("<75f", *d))
        h.u.mem_write(desc + 0xc4, struct.pack("<i", -1))
        h.call(fn, (desc, 0, 0, caps), xmm={1: x, 2: y})
        raw = bytes(h.u.mem_read(desc, 300))
        T = transform(rnd)
        s.reset()
        s.brk = s.heap_keep
        s.u.mem_write(0x180891030, struct.pack("<4f", 1, 0, 0, 0))
        zero = [s.put(bytes(0x200)) for _ in range(3)]
        view = s.put(bytes(0x10000))
        for off, z in zip((0xe1e8, 0xe1f0, 0xf3e8), zero):
            s.u.mem_write(view + off, struct.pack("<Q", z))
        eye = [f32(x) for x in ((i * 97) % 4001 - 2000, (i * 211) % 4001 - 2000.5, (i * 31) % 501)]  # the view's origin, +0x10
        s.u.mem_write(zero[0] + 0x10, struct.pack("<3f", *eye))
        rec = bytearray(0x700)
        rec[0x18:0x18 + 300] = raw
        struct.pack_into("<12f", rec, 0x144, *T)
        rec[0x1ea] = 0xff
        struct.pack_into("<f", rec, 0x1b8, 1.0)
        gpu = s.put(bytes(480))
        s.call(0x1801b14b0, (view, s.put(bytes(rec)), gpu))
        g = bytes(s.u.mem_read(gpu, 480))
        out.append({"kind": kind, "apex": apex, "D": D, "size": [x, y], "T": T, "eye": eye, "shape": struct.unpack_from("<I", g, 0xcc)[0],
                    "gpu": list(struct.unpack_from("<20f", g, 0x140))})
    for size, a, D in [(0, 0, 0), (5, 0, 256), (30, 0.5, 256), (30, -0.5, 256), (120, 1, 1), (45, -1, 0), (12.5, 0.99, 1000)]:
        h.fresh()
        p = h.put(bytes(16))
        h.call(0x180c2fa70, (p,), xmm={1: f32(size), 2: f32(a), 3: f32(D)})
        sizes.append({"in": [f32(size), f32(a), f32(D)], "out": list(h.readf(p, 2))})
    print(json.dumps({"records": out, "sizes": sizes}))


if __name__ == "__main__":
    main()

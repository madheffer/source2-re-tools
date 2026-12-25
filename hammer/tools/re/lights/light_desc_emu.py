"""scenesystem.dll 20261124 0x1804a3ce0 types 2 (a directional light), 1 (a point light, unsplit and as six pieces) and 3 (a spot light) run in unicorn: the
expected outputs of web/src/lib/lights/barn-desc.ts directionalDesc (barn-desc.vectors.json "directional").

0x1804a3ce0(desc, transform, light, 0, 1.0) with light +0 = 2 (type), +0x04 colour, +0xa4 the direction; the 300-byte
description (desc) and the 3x4 transform it writes are dumped. V_atan2f / V_sincosf / V_tanf / V_sinf / V_cosf go to tier0_20261124.dll loaded
natively (ctypes; the CRT's FMA3 path, as on a real run). Any other import stops the run with its name.

python tools/re/lights/light_desc_emu.py > web/src/lib/lights/scene-light-desc.vectors.json
"""
import ctypes, json, math, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RSP, \
    UC_X86_REG_RIP, UC_X86_REG_RAX, UC_X86_REG_GS_BASE  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402

STUBS = 0x7ff0_0000
fbits, bitsf, f32 = rn_emu.fbits, rn_emu.bitsf, rn_emu.f32


class SunEmu(rn_emu.Emu):
    def __init__(self):
        super().__init__("scenesystem_20261124.dll", rsqrt=rn_emu.amd_rsqrt(), dpps=True)
        u = self.u
        u.mem_map(STUBS, 0x10000)
        u.mem_write(STUBS, b"\xc3" * 0x10000)
        self.n_stub = 0
        t0 = ctypes.WinDLL(os.path.abspath(os.path.join(rn_emu.BIN, "tier0_20261124.dll")))
        atan2 = t0.V_atan2f
        atan2.restype, atan2.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
        sincos = t0.V_sincosf
        sincos.restype, sincos.argtypes = None, [ctypes.c_float, ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float)]

        def h_atan2(uc):
            y = bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff)
            x = bitsf(uc.reg_read(UC_X86_REG_XMM1) & 0xffffffff)
            uc.reg_write(UC_X86_REG_XMM0, fbits(atan2(y, x)))
            self._ret(uc)

        def h_sincos(uc):
            a = bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff)
            s, c = ctypes.c_float(), ctypes.c_float()
            sincos(a, ctypes.byref(s), ctypes.byref(c))
            uc.mem_write(uc.reg_read(UC_X86_REG_RDX), struct.pack("<f", s.value))
            uc.mem_write(uc.reg_read(UC_X86_REG_R8), struct.pack("<f", c.value))
            self._ret(uc)

        def native1(fn):
            fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]

            def h(uc):
                uc.reg_write(UC_X86_REG_XMM0, fbits(fn(bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff))))
                self._ret(uc)
            return h

        hooks = {b"V_atan2f": h_atan2, b"V_sincosf": h_sincos, b"V_tanf": native1(t0.V_tanf),
                 b"V_sinf": native1(t0.V_sinf), b"V_cosf": native1(t0.V_cosf)}
        self.pe.parse_data_directories()
        for e in self.pe.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                name = i.name or b"?"
                fn = hooks.get(name) or self._unhandled((e.dll + b"!" + name).decode())
                u.mem_write(i.address, struct.pack("<Q", self._stub(fn)))
        # 0x1804a7160 copies a function-local static frustum (0x180897470) that 0x1804a6d80(static, 0) builds on
        # first use behind a thread-safe static guard (gs:[0x58] TLS epoch): a TEB whose epoch passes the guard, and
        # the static built here once, as the first call would build it
        teb = self.malloc(0x100)
        tls = self.malloc(0x100)
        blk = self.malloc(0x100)
        u.mem_write(teb + 0x58, struct.pack("<Q", tls))
        for k in range(32):
            u.mem_write(tls + 8 * k, struct.pack("<Q", blk))
        u.mem_write(blk + 0x40, struct.pack("<i", 0x7fffffff))
        u.reg_write(UC_X86_REG_GS_BASE, teb)
        self.call(0x1804a6d80, (0x180897470, 0))
        self.img = bytes(u.mem_read(self.base, len(self.img)))  # reset() keeps the import table and the static
        self.heap_keep = self.brk

    def _stub(self, fn):
        a = STUBS + self.n_stub * 16
        self.n_stub += 1
        self.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, data: fn(uc), begin=a, end=a)
        return a

    def _unhandled(self, name):
        def f(uc):
            raise RuntimeError("unhandled import " + name)
        return f

    def _ret(self, uc):
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)


def run(emu, direction, color, kind=2, rng=0.0, atten=(0.0, 0.0, 1.0), pos=(0.0, 0.0, 0.0), scale=1.0):
    """kind 2: +0xa4 the direction; kind 1 (a point light, unsplit: param_4 0): +0x1c the range, +0x24.. the
    constant / linear / quadratic attenuation, +0x98 the position, param_5 the falloff-match scale"""
    emu.reset()
    emu.brk = emu.heap_keep
    light = bytearray(0x200)
    struct.pack_into("<i", light, 0, kind)
    struct.pack_into("<3f", light, 4, *color)
    struct.pack_into("<f", light, 0x1c, rng)
    struct.pack_into("<3f", light, 0x24, *atten)
    struct.pack_into("<3f", light, 0x98, *pos)
    struct.pack_into("<3f", light, 0xa4, *direction)
    pl = emu.put(light)
    desc = emu.put(bytes(0x200))
    tr = emu.put(bytes(0x40))
    emu.call(0x1804a3ce0, (desc, tr, pl, 0), stack=[("f", scale)])
    return emu.readf(desc, 75), emu.readf(tr, 12)


def run_spot(emu, fwd, up, color, rng, atten, inner, outer, near, pos, scale):
    """kind 3: +0xa4 forward, +0xb0 up, +0x30 / +0x34 the inner / outer half angles in degrees, +0x94 the near plane"""
    emu.reset()
    emu.brk = emu.heap_keep
    light = bytearray(0x200)
    struct.pack_into("<i", light, 0, 3)
    struct.pack_into("<3f", light, 4, *color)
    struct.pack_into("<f", light, 0x1c, rng)
    struct.pack_into("<3f", light, 0x24, *atten)
    struct.pack_into("<2f", light, 0x30, inner, outer)
    struct.pack_into("<f", light, 0x94, near)
    struct.pack_into("<3f", light, 0x98, *pos)
    struct.pack_into("<3f", light, 0xa4, *fwd)
    struct.pack_into("<3f", light, 0xb0, *up)
    pl = emu.put(light)
    desc = emu.put(bytes(0x200))
    tr = emu.put(bytes(0x40))
    emu.call(0x1804a3ce0, (desc, tr, pl, 1), stack=[("f", scale)])
    return emu.readf(desc, 75), emu.readf(tr, 12)


def pieces(emu):
    """type 1 with param_4 = 1: the six descriptions of a shadowed point light and their count"""
    out = []
    for rng, atten, pos, near, scale in [(100, (0, 0, 1), (10, -20, 30), 1, 0.15), (37.5, (1, 0.5, 0.01), (-3.25, 7.5, 1e3), 1, 0.15),
                                         (512, (0, 1, 0), (0, 0, 0), 1, 0.15), (1000, (0, 0, 1), (512, 0, -64), 2, 1.0)]:
        emu.reset()
        emu.brk = emu.heap_keep
        light = bytearray(0x200)
        struct.pack_into("<i", light, 0, 1)
        struct.pack_into("<3f", light, 4, 1.0, 0.5, 0.25)
        struct.pack_into("<f", light, 0x1c, rng)
        struct.pack_into("<3f", light, 0x24, *atten)
        struct.pack_into("<f", light, 0x94, near)
        struct.pack_into("<3f", light, 0x98, *pos)
        pl = emu.put(light)
        desc = emu.put(bytes(0x1000))
        tr = emu.put(bytes(0x400))
        n = emu.call(0x1804a3ce0, (desc, tr, pl, 1), stack=[("f", f32(scale))])
        f = emu.readf(desc, 75 * 6)
        out.append({"range": f32(rng), "atten": [f32(a) for a in atten], "pos": [f32(p) for p in pos], "near": near, "scale": f32(scale), "n": n & 0xffffffff,
                    "f": [[None if math.isnan(x) else x for x in f[75 * i:75 * i + 75]] for i in range(6)],
                    "t": [emu.readf(tr + 48 * i, 12) for i in range(6)]})
    return out


def spots(emu):
    out = []
    def axes(p, y):
        p, y = math.radians(p), math.radians(y)
        return ([f32(math.cos(p) * math.cos(y)), f32(math.cos(p) * math.sin(y)), f32(-math.sin(p))],
                [f32(math.sin(p) * math.cos(y)), f32(math.sin(p) * math.sin(y)), f32(math.cos(p))])
    for i, (p, y) in enumerate([(0, 0), (0, 90), (30, 45), (-20, 200), (89, 10), (-75, 301), (12.5, 133), (5, -60)]):
        fwd, up = axes(p, y)
        rng, inner, outer, near = [(32000, 60, 60, 1), (512, 30, 45, 1)][i % 2] if i < 6 else (1000, 10, 70, 2)
        pos = [f32(100 * i), f32(-33.3 * i), f32(7.7)]
        atten = [(0, 1, 0), (0, 0, 1)][i % 2]
        f, t = run_spot(emu, fwd, up, (1000.0, 500.0, 250.0), f32(rng), atten, f32(inner), f32(outer), f32(near), pos, f32(0.15))
        out.append({"fwd": fwd, "up": up, "range": rng, "inner": inner, "outer": outer, "near": near, "pos": pos, "atten": atten,
                    "f": [None if math.isnan(x) else x for x in f], "t": t})
    return out


def main():
    emu = SunEmu()
    dirs = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (0, 1, 0), (-1, 0, 0), (0.6, 0.0, 0.8), (0.3, -0.4, 0.866025),
            (-0.5, 0.5, 0.7071068), (0.1, 0.2, -0.97468), (0.70710677, 0.70710677, 0), (0.25, -0.9, 0.3570714)]
    out = []
    for d in dirs:
        d = [f32(x) for x in d]
        f, t = run(emu, d, (1.0, 0.5, 0.25))
        out.append({"dir": d, "f": [None if math.isnan(x) else x for x in f], "t": t})
    points = []
    for rng, atten, pos, scale in [(100, (0, 0, 1), (0, 0, 0), 0.15), (256, (0, 0, 1), (10, -20, 30), 0.15),
                                   (37.5, (1, 0.5, 0.01), (-3.25, 7.5, 1e3), 0.15), (1000, (0, 1, 0), (512, 0, -64), 1.0),
                                   (12, (0.3, 0, 0), (0.1, 0.2, 0.3), 0.5)]:
        f, t = run(emu, (0, 0, 0), (1.0, 0.5, 0.25), 1, f32(rng), [f32(a) for a in atten], [f32(p) for p in pos], f32(scale))
        points.append({"range": f32(rng), "atten": [f32(a) for a in atten], "pos": [f32(p) for p in pos], "scale": f32(scale),
                       "f": [None if math.isnan(x) else x for x in f], "t": t})
    print(json.dumps({"directional": out, "point": points, "spot": spots(emu), "pieces": pieces(emu)}))


if __name__ == "__main__":
    main()

"""client.dll 20261124 0x1802813c0 (the scene object of a tool light probe volume, filled from the entity's keys) run in
unicorn: the expected outputs of web/src/lib/lights/light-probe-record.ts.

The entity side (param_1) holds what the key parser 0x1802823a0 writes (+0x10 the texture, +0x38 / +0x44 the box, +0x69
is_selected_in_hammer, +0x6a show_lpv_sample_grid, +0x6c voxel_size, +0x70 the colour, +0x80 light_probe_size,
+0x8c light_probe_atlas). The interfaces are stubs: scenesystem vf 0x198 hands out the well-known textures, the texture
system's vf 0x2c8 the bound texture's size (read from the texture itself here), the engine's vf 0xb0 answers 1 (a tool).
gameinfo WorldRenderer/LPVEdgeBlending is 0, as csgo's gameinfo.gi sets it.

python tools/re/lights/light_probe_record_emu.py > web/src/lib/lights/light-probe-record.vectors.json
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402
from env_map_record_emu import matrix  # noqa: E402
f32 = rn_emu.f32
SCENE, ENGINE, TEXTURES, RESOURCES = 0x182796c50, 0x182796a90, 0x182796c00, 0x182796b78


class E(rn_emu.Emu):
    def __init__(self, dll):
        super().__init__(dll)
        # the zeroed data after the image's stored bytes
        at = self.base + ((len(self.img) + 0xfff) & ~0xfff)
        end = self.base + ((self.pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff)
        if end > at:
            self.u.mem_map(at, end - at)

    def _hook_estimates(self):
        pass  # the function has none, and client.dll is long to disassemble

    def fill(self, c):
        self.reset()
        self.u.mem_protect(rn_emu.HEAP, rn_emu.HEAP_SZ)
        tex = lambda w, h, d: self.put(bytes(0x40) + struct.pack("<4h", w, h, d, 0) + bytes(0x40))
        black, checker, own = tex(2, 2, 2), tex(128, 128, 768), tex(*c["texture"]) if c["texture"] else 0
        zero = self.put(b"\x33\xc0\xc3")
        one = self.put(b"\xb8\x01\x00\x00\x00\xc3")
        known = self.put(b"\x48\xb8" + struct.pack("<Q", black) + b"\x48\x89\x02\x48\x89\xd0\xc3")  # *rdx = black
        size = self.put(b"\x48\x8d\x42\x40\xc3")  # lea rax, [rdx + 0x40]
        def dev(**at):
            vt = [zero] * 0x100
            for k, v in at.items():
                vt[int(k[1:], 16) // 8] = v
            return self.put(struct.pack("<Q", self.put(struct.pack("<256Q", *vt))))
        for g, v in ((SCENE, dev(_198=known)), (ENGINE, dev(_b0=one)), (TEXTURES, dev(_2c8=size)), (RESOURCES, dev())):
            self.u.mem_write(g, struct.pack("<Q", v))
        self.u.mem_write(0x1823817b0, struct.pack("<2Q", checker, checker))
        self.u.mem_write(0x1823817c0, struct.pack("<Bxxxi", 0, -0x7fffffff))   # LPVEdgeBlending, its guard: read already
        self.u.mem_write(0x1823817c8, struct.pack("<Bxxxi", 0, -0x7fffffff))
        teb = self.put(bytes(0x100))
        slot = self.put(struct.pack("<Q", self.put(bytes(0x200))) * 0x200)
        self.u.mem_write(teb + 0x58, struct.pack("<Q", slot))
        self.u.reg_write(rn_emu.UC_X86_REG_GS_BASE, teb)
        e = bytearray(0x100)
        struct.pack_into("<Q", e, 0x10, own)
        struct.pack_into("<6f", e, 0x38, *c["mins"], *c["maxs"])
        e[0x69], e[0x6a] = c["selected"], c["grid"]
        struct.pack_into("<f3f", e, 0x6c, c["voxel"], 1, 1, 1)
        struct.pack_into("<6i", e, 0x80, *c["size"], *c["atlas"])
        obj = self.put(bytes(0x400))
        self.call(0x1802813c0, (self.put(e), obj, self.putf(*c["t"]), 1))
        out = list(struct.unpack("<32I", self.read(obj + 0x130, 0x80)))
        for i in (0x13, 0x1b, 0x1f, 0xf):  # the three texture indices and the unread flags
            out[i] = 0
        return out


def main():
    emu, r, out = E("client_20261124.dll"), random.Random(11), []
    for k in range(28):
        ang = (0, 0, 0) if k % 4 == 0 else (0, 90, 0) if k % 4 == 1 else [r.uniform(-180, 180) for _ in range(3)]
        big = k % 7 == 3
        c = {"t": matrix(*ang, [r.uniform(-4000, 4000) for _ in range(3)]),
             "mins": [f32(-r.uniform(1, 9000 if big else 900)) for _ in range(3)],
             "maxs": [f32(r.uniform(1, 9000 if big else 900)) for _ in range(3)],
             "voxel": f32(r.choice([0, 12, 24, 48, 48, r.uniform(0, 200)])),
             "texture": None if k % 5 == 0 else r.choice([[40, 40, 240], [24, 24, 96], [88, 88, 528], [7, 5, 6]]),
             "size": [0, 0, 0], "atlas": [0, 0, 0], "selected": int(k % 3 == 0), "grid": int(k % 6 == 0)}
        if k % 9 == 4:
            c["size"], c["atlas"] = [12, 20, 6], [4, 8, 10]
        if k == 26:
            c["mins"], c["maxs"] = [-10, -10, -10], [10, 10, 10]
        out.append({"in": c, "out": emu.fill(c)})
    print(json.dumps(out))


if __name__ == "__main__":
    main()

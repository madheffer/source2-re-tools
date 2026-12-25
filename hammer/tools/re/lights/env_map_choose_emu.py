"""scenesystem.dll 20261124 ChooseEnvironmentMap 0x1801bf6f0 (the one environment map of an object with a lighting origin),
run in unicorn: the expected outputs of chooseEnvMap in web/src/lib/lights/env-map-choose.ts.

python tools/re/lights/env_map_choose_emu.py > web/src/lib/lights/env-map-choose.vectors.json
"""
import json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402
f32 = rn_emu.f32
ENTER = 0x1801bf75b  # call [rip + d]: the profiler scope, which hands back the function to call at the end


class E(rn_emu.Emu):
    def choose(self, maps, valid, p):
        self.reset()
        done = self.put(b"\xc3")
        enter = self.put(b"\x48\xb8" + struct.pack("<Q", done) + b"\xc3")
        slot = ENTER + 6 + struct.unpack("<i", self.read(ENTER + 2, 4))[0]
        self.u.mem_write(slot, struct.pack("<Q", enter))
        lst, info = bytearray(0x90 * len(maps) + 16), bytearray(0x128 * len(maps) + 16)
        for i, m in enumerate(maps):
            at = 0x90 * i
            struct.pack_into("<12f", lst, at + 0x10, *m["t"])
            struct.pack_into("<i", lst, at + 0x44, 1 if m["box"] else 0)
            struct.pack_into("<7f", lst, at + 0x48, *m["mins"], *m["maxs"], m["radius"])
            struct.pack_into("<i", lst, at + 0x80, m["level"])
            info[0x128 * i + 0x120] = valid[i]
        b = self.put(bytes(0xf400))
        self.u.mem_write(b + 0xe3e8, struct.pack("<ii", len(maps), 0))
        self.u.mem_write(b + 0xe3f0, struct.pack("<Q", self.put(lst)))
        self.u.mem_write(b + 0xe4e8, struct.pack("<Q", self.put(info)))
        out = self.call(0x1801bf6f0, (b, self.putf(*p)))
        return struct.unpack("<i", struct.pack("<I", out & 0xffffffff))[0]


def turned(r, scale):
    a, b, c = (r.uniform(-math.pi, math.pi) for _ in range(3))
    sa, ca, sb, cb, sc, cc = math.sin(a), math.cos(a), math.sin(b), math.cos(b), math.sin(c), math.cos(c)
    m = [[cb * ca, sc * sb * ca - cc * sa, cc * sb * ca + sc * sa], [cb * sa, sc * sb * sa + cc * ca, cc * sb * sa - sc * ca],
         [-sb, sc * cb, cc * cb]]
    return [[x * scale for x in row] for row in m]


def main():
    emu, r = E("scenesystem_20261124.dll"), random.Random(5)
    cases = []
    for k in range(80):
        n = r.choice([0, 1, 2, 3, 6, 12]) if k > 4 else k
        maps = []
        for _ in range(n):
            if maps and r.random() < 0.2:  # the same one again: a tie
                maps.append(dict(maps[-1], level=r.choice([maps[-1]["level"], r.randint(-1, 2)])))
                continue
            R = turned(r, r.choice([1, 1, 2])) if r.random() < 0.6 else [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
            t = [v for row in R for v in (*row, float(r.randint(-300, 300)))]
            h = [float(r.randint(20, 400)) for _ in range(3)]
            maps.append({"t": [f32(x) for x in t], "box": r.random() < 0.65, "radius": float(r.randint(30, 400)),
                         "mins": [-x for x in h], "maxs": [f32(x * r.choice([1, 0.5])) for x in h], "level": r.randint(-1, 2)})
        valid = [0 if r.random() < 0.15 else 1 for _ in maps]
        span = r.choice([200, 600, 3000])
        p = [f32(r.uniform(-span, span)) for _ in range(3)] if k % 5 else [float(r.randint(-300, 300)) for _ in range(3)]
        cases.append({"maps": maps, "valid": valid, "p": p, "out": emu.choose(maps, valid, p)})
    print(json.dumps(cases))


if __name__ == "__main__":
    main()

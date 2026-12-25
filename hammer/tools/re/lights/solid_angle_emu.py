"""FUN_180c29520 (hammer.dll 20261112: a barn light's solid angle) in unicorn, V_acosf / V_atanf / V_sinf of tier0 run
natively, over inputs a run makes: writes `solidAngle` of web/src/lib/lights/barn-desc.vectors.json again (its earlier values
came from a harness with other arc functions). Args: the json file."""
import ctypes, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import rn_emu  # noqa: E402
from hammer_emu import HammerEmu, fbits, bitsf  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_XMM2  # noqa: E402


def main(path):
    t0 = ctypes.WinDLL(os.path.abspath(os.path.join(rn_emu.BIN, "tier0_20261112.dll")))
    box = {}

    def native(fn):
        fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]

        def h(uc):
            uc.reg_write(UC_X86_REG_XMM0, fbits(fn(bitsf(uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff))))
            box["e"]._ret(uc)
        return h
    e = box["e"] = HammerEmu(extra={b"V_acosf": native(t0.V_acosf), b"V_atanf": native(t0.V_atanf)})
    d = json.load(open(path))
    rnd = random.Random(29520)

    def solid(inv, apex):
        e.fresh()
        e.call(0x180c29520, (e.putf(*inv), e.putf(*apex)), xmm={2: 0.007957747})
        return e.xmm0f()

    def inverse(sx, sy, sz, rng, hx, hy):
        e.fresh()
        out, inv = e.putf(*[0] * 16), e.putf(*[0] * 16)
        e.call(0x180c31270, (out, e.putf(sx, sy, sz), 0, e.putf(hx, hy)), xmm={2: rng})
        e.call(0x180c00210, (out, inv))
        apex = e.putf(*[0] * 4)
        e.call(0x180c2f8f0, (apex, e.putf(sx, sy, sz), 0, e.putf(hx, hy)), xmm={2: rng})
        return list(e.readf(inv, 16)), list(e.readf(apex, 4))
    out = [{**v, "f": solid(v["inv"], v["apex"])} for v in d["solidAngle"][:20]]
    print("changed", sum(a["f"] != b["f"] for a, b in zip(out, d["solidAngle"])))
    while len(out) < 120:
        z = rnd.choice([0, rnd.uniform(1e-4, 0.01), rnd.uniform(0.01, 1)])
        inv, apex = inverse(rnd.uniform(1, 200), rnd.uniform(1, 200), z, rnd.uniform(32, 4000), rnd.uniform(-300, 300), rnd.uniform(-300, 300))
        out.append({"inv": inv, "apex": apex, "f": solid(inv, apex)})
    d["solidAngle"] = out
    if len(sys.argv) > 2:
        json.dump(d, open(path, "w", newline="\n"), separators=(",", ":"))


main(sys.argv[1])

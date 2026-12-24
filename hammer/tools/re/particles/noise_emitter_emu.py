"""Run particles 20261124's C_OP_NoiseEmitter (post-load 0x180108b70, context 0x180108c10, reset 0x180108c40, emit 0x180108d90,
may-create-more 0x180108cf0) in unicorn, over a run of steps with a moving control point, and a reset in some. Writes the fields
and what each step left for noise-emitter.test.ts. Plat_MSTime answers the step's `ms`.

    python noise_emitter_emu.py <out.json> [cases] [seed]
"""
import json, sys
from emitter_emu import *

VT, NOW = 0x1804e6830, [0]
hook_import(0x1804674f0, lambda uc: uc.reg_write(UC_X86_REG_RAX, NOW[0]))
between = lambda a, b: F(R.uniform(a, b))


def one():
    c = Collection(); B = c.BASE; ver = R.choice([1, 14]); seed = R.randint(0, 4095); top = R.randint(2, 9)
    u.mem_write(DEF, bytes(0x400)); i32(DEF + 8, ver); u64(DEFP, DEF); u64(B + 0x18, DEFP); u.mem_write(B + 0x800, bytes(0x200))
    i32(B + 0x910, 0, seed, 0); i32(B + 0x7c, MAX); i32(B + 0x74, 0, 0); i32(B + 0x944, top); at = c.attr(8, 1, [0.0] * MAX)
    u64(B + 0x168, B + 0x800); u64(B + 0x170, B + 0x1000); i32(B + 0x164, 64); u.mem_write(B + 0x800, bytes(range(64)))
    f = dict(m_flEmissionDuration=R.choice([0.0, 0.0, between(0.1, 0.8), -1.0]), m_flStartTime=R.choice([0.0, 0.0, between(0, 0.3)]), m_flEmissionScale=between(-1, 2), m_nScaleControlPoint=R.choice([-1, -1, 2]), m_nScaleControlPointField=R.choice([-1, 0, 1, 2, 3]),
             m_nWorldNoisePoint=R.choice([-1, 1]), m_bAbsVal=R.random() < 0.4, m_bAbsValInv=R.random() < 0.3, m_flOffset=between(-9, 9), m_flOutputMin=between(-100, 50), m_flOutputMax=between(20, 400), m_flNoiseScale=between(0, 9),
             m_flWorldNoiseScale=between(0, 0.3), m_vecOffsetLoc=[between(-50, 50) for _ in range(3)], m_flWorldTimeScale=R.choice([0.0, 0.0, between(0, 0.01)]), m_flOpEndFadeOutTime=R.choice([0.0, 0.0, between(0.2, 1)]))
    u.mem_write(OBJ, bytes(0x2000)); u64(OBJ, VT); u.mem_write(CTXE, bytes(0x100)); put(OBJ + 0x194, [f["m_flOpEndFadeOutTime"]])
    put(OBJ + 0x1e8, [f["m_flEmissionDuration"], f["m_flStartTime"], f["m_flEmissionScale"]]); i32(OBJ + 0x1f4, f["m_nScaleControlPoint"], f["m_nScaleControlPointField"], f["m_nWorldNoisePoint"])
    byte(OBJ + 0x200, f["m_bAbsVal"]); byte(OBJ + 0x201, f["m_bAbsValInv"]); put(OBJ + 0x204, [f[n] for n in ("m_flOffset", "m_flOutputMin", "m_flOutputMax", "m_flNoiseScale", "m_flWorldNoiseScale")] + f["m_vecOffsetLoc"] + [f["m_flWorldTimeScale"]])
    call(0x180108b70, OBJ, DEF); call(0x180108c10, OBJ, B, CTXE); k = dict(version=ver, seed=seed, top=top, f=f, steps=[]); t = 0.0; again = R.choice([-1, -1, 3, 5]); was = [[between(-99, 99) for _ in range(3)] for _ in range(3)]
    for s in range(8):
        if s == again: put(B + 0x60, [t]); call(0x180108c40, OBJ, B, CTXE)
        dt = F(R.choice([0.1, between(0.001, 0.1)])); prev = t; t = F(t + dt); strength = R.choice([1.0, between(0.1, 1)]); NOW[0] = R.randint(0, 2 ** 31); cps = [[between(-3, 9) for _ in range(3)] for _ in range(3)]
        put(B + 0x40, [t] * 5); put(B + 0x54, [prev]); put(B + 0x64, [dt])
        for i in range(3): put(B + 0x1000 + 0xe0 * i, cps[i] + was[i])
        n0 = struct.unpack("<i", u.mem_read(B + 0x74, 4))[0]; set_xmm_f(3, strength); call(0x180108d90, OBJ, OUTP, B, 0, (CTXE,)); n1 = struct.unpack("<i", u.mem_read(B + 0x74, 4))[0]
        call(0x180108cf0, OBJ, B, CTXE)
        k["steps"].append(dict(dt=dt, strength=strength, reset=s == again, ms=NOW[0], cps=cps, prev=was, times=get(at, n1)[n0:], more=bool(u.reg_read(UC_X86_REG_RAX) & 0xff), drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0])); was = cps
        if R.random() < 0.3 and n1 > 4: i32(B + 0x74, n1 // 2); k["steps"][-1]["left"] = n1 // 2
    return k


if __name__ == "__main__":
    R.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 20261228); out = [one() for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 25)]
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":")); print(len(out), "cases", sum(len(s["times"]) for k in out for s in k["steps"]), "particles")

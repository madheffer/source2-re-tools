"""hammer.dll 20261112's CMapDeformerPath lattice fit 0x180c25ac0(lattice, {count, points}, start, end, maxError) in
unicorn (→ 0x180c27300, 0x180c1b520, 0x180c1a780, 0x180c19cd0 / 0x180c19690, 0x180c1d060 / 0x180c1d4a0, 0x180c28240),
and tier0's V_acosd: the expected outputs of web/src/lib/deform/path-lattice-f32.ts and lib/uv-unwrap/crt-acosd.ts.

    python path_lattice_emu.py <trig.json> <out.json>

tier0's V_sincosf (0x180c042c0's only import call) takes the FMA3 path on the hardware, which unicorn cannot run: it is
hooked and answers from <trig.json> ({"sin"|"cos": {bits: value}}, written by the TS port crt-sincosf.ts, checked on
its own). Later arguments depend on earlier answers, so rerun until nothing is missing. V_acosd (AMD libm acos, no FMA
path) and V_roundf run as they are. The static initializers 0x180048a80 (identity quaternion 0x18677c0d0) and
0x180058a70 (origin 0x18251cdf0) are applied by hand. Every dpps of 0x180bf0000-0x180c30000 is hooked with rn_emu.py's
hardware lane order. Lattice layout as lattice_deform_emu.py.
"""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lattice_deform_emu import hook_dpps  # noqa: E402
import capstone  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_XMM2, UC_X86_REG_XMM3, UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RDX, UC_X86_REG_R8  # noqa

FIT, AXIS_ANGLE = 0x180c25ac0, 0x180c042c0
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
FB = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
R = random.Random(23)
_CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)


def sincos_target(u):
    for i in _CS.disasm(weld_emu.hpe.get_data(AXIS_ANGLE - 0x180000000, 0xc0), AXIS_ANGLE):
        if i.mnemonic == "call" and "rip +" in i.op_str:
            slot = i.address + i.size + int(i.op_str.split("rip + ")[1].rstrip("]"), 16)
            return struct.unpack("<Q", bytes(u.mem_read(slot, 8)))[0]
    raise RuntimeError("no V_sincosf call")


class Emu:
    def __init__(self, table):
        self.e = weld_emu.Emu()
        self.table, self.seen = table, {"sin": set(), "cos": set()}
        u = self.e.u
        hook_dpps(self.e)
        t = sincos_target(u)
        u.hook_add(UC_HOOK_CODE, self.sincos, begin=t, end=t)
        u.mem_write(0x18677c0d0, struct.pack("<4f", 0, 0, 0, 1))
        u.mem_write(0x18251cdf0, bytes(16))

    def val(self, kind, bits):
        self.seen[kind].add(bits)
        return self.table.get(kind, {}).get(str(bits), 0.0)

    def sincos(self, uc, addr, size, data):
        bits = uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff
        uc.mem_write(uc.reg_read(UC_X86_REG_RDX), struct.pack("<f", self.val("sin", bits)))
        uc.mem_write(uc.reg_read(UC_X86_REG_R8), struct.pack("<f", self.val("cos", bits)))
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)

    def fit(self, c):
        e = self.e
        L = e.put(bytes(0x80))
        e.u.mem_write(L + 0x20, struct.pack("<3f", *c["size"]))
        pts = [x for p in c["poly"] for x in p]
        vec = e.put(struct.pack("<iiQ", len(c["poly"]), 0, e.put(struct.pack("<%df" % len(pts), *pts))))
        e.call(FIT, L, vec, stack=(FB(c["maxError"]),), xmm={UC_X86_REG_XMM2: c["start"], UC_X86_REG_XMM3: c["end"]})
        u = e.u
        hd = struct.unpack("<3f3ii", bytes(u.mem_read(L + 0x20, 0x1c)))
        out = {"counts": list(hd[3:6]), "mode": hd[6]}
        for key, off in (("points", 0x40), ("handles", 0x58)):
            n, _, p = struct.unpack("<iiQ", bytes(u.mem_read(L + off, 16)))
            out[key] = list(struct.unpack("<%df" % (3 * n), bytes(u.mem_read(p, 12 * n)))) if n else []
        return out

    def acosd(self, x):
        u = self.e.u
        u.reg_write(UC_X86_REG_XMM0, struct.unpack("<Q", struct.pack("<d", x))[0])
        self.e.call(weld_emu.T0_EXPORTS["V_acosd"])
        return struct.unpack("<d", struct.pack("<Q", u.reg_read(UC_X86_REG_XMM0) & (2 ** 64 - 1)))[0]


def v3(lo, hi):
    return [F(R.uniform(lo, hi)) for _ in range(3)]


def case():
    n = R.randint(2, 5)
    pos = [v3(-600, 600)]
    for _ in range(n - 1):
        step = R.choice([v3(-300, 300), [F(R.uniform(50, 300)), 0.0, 0.0], [0.0, 0.0, F(R.uniform(-200, 200))]])
        pos.append([F(pos[-1][k] + step[k]) for k in range(3)])
    kind = R.random()
    tan = lambda: [0.0, 0.0, 0.0] if kind < 0.2 else v3(-120, 120)
    tin, tout = [tan() for _ in range(n)], [tan() for _ in range(n)]
    poly = []
    for i in range(n - 1):
        poly += [pos[i], [F(tout[i][k] + pos[i][k]) for k in range(3)], [F(tin[i + 1][k] + pos[i + 1][k]) for k in range(3)]]
    poly.append(pos[-1])
    r = R.random()
    if r < 0.4:
        start, end = 0.0, 1.0
    elif r < 0.85:
        a, b = sorted(F(R.random()) for _ in range(2))
        start, end = a, b
    else:
        start, end = F(R.uniform(-0.2, 1.2)), F(R.uniform(-0.2, 1.2))
    return {"poly": poly, "size": v3(16, 512), "start": start, "end": end,
            "maxError": R.choice([0.5, 0.5, F(R.uniform(0.01, 5)), 0.0, 25.0])}


def acos_inputs():
    xs = [1.0, -1.0, 0.0, -0.0, 0.5, -0.5, 1e-20, -1e-20, 2 ** -56, 2 ** -57, 0.9999999999, -0.9999999999, 1.5, -2.0, math.nan]
    xs += [R.uniform(-1, 1) for _ in range(3000)] + [F(R.uniform(-1, 1)) for _ in range(3000)]
    xs += [R.choice([-1, 1]) * (1 - 10 ** R.uniform(-15, -1)) for _ in range(1000)]
    return xs


def main(table_path, path):
    table = json.load(open(table_path)) if os.path.exists(table_path) else {}
    em = Emu(table)
    res = [{"case": c, "out": em.fit(c)} for c in [case() for _ in range(160)]]
    acos = [[x, em.acosd(x)] for x in acos_inputs()]
    seen = {k: sorted(v) for k, v in em.seen.items()}
    missing = sum(1 for k in seen for b in seen[k] if str(b) not in table.get(k, {}))
    enc = lambda x: struct.unpack("<Q", struct.pack("<d", x))[0]
    with open(path, "w") as fh:
        json.dump({"args": seen, "cases": res, "acosd": [["%016x" % enc(a), "%016x" % enc(b)] for a, b in acos]}, fh,
                  separators=(",", ":"))
    print("cases", len(res), "trig args", {k: len(v) for k, v in seen.items()}, "missing", missing)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

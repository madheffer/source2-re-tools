"""hammer.dll 20261112's lattice data producers in unicorn: the rest grid 0x180c28240 (→ BEZIER handles 0x180c248e0)
and CMapDeformerSimple's bend lattice 0x180c24c20; the expected outputs of web/src/lib/deform/lattice-f32.ts
restLatticeF32 and bend-f32.ts.

    python bend_lattice_emu.py <trig.json> <out.json>

tier0's V_sincosf / V_tanf take the FMA3 path on the hardware, which unicorn cannot run: both are hooked and answer
from <trig.json> ({"sin"|"cos"|"tan": {bits: value}}, written by the TS ports crt-sincosf.ts / crt-tanf.ts, checked
on their own). The arguments do not depend on the answers within a case, so a run with an incomplete table lists them;
rerun until nothing is missing. Lattice layout as lattice_deform_emu.py.
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
import capstone  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM2, UC_X86_REG_XMM3, UC_X86_REG_XMM0, UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RDX, UC_X86_REG_R8  # noqa

REST, BEND = 0x180c28240, 0x180c24c20
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
R = random.Random(11)
_CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)


def iat():
    out = {}
    for i in _CS.disasm(weld_emu.hpe.get_data(BEND - 0x180000000, 0x900), BEND):
        if i.mnemonic == "call" and "rip +" in i.op_str:
            slot = i.address + i.size + int(i.op_str.split("rip + ")[1].rstrip("]"), 16)
            out.setdefault(slot, []).append(i.address)
    return out


class Emu:
    def __init__(self, table):
        self.e = weld_emu.Emu()
        self.table, self.seen = table, {"sin": set(), "cos": set(), "tan": set()}
        u = self.e.u
        for slot, sites in iat().items():  # V_sincosf is called five times, V_tanf once
            tgt = struct.unpack("<Q", bytes(u.mem_read(slot, 8)))[0]
            kind = "sincos" if len(sites) > 1 else "tan"
            u.hook_add(UC_HOOK_CODE, self.hook, begin=tgt, end=tgt, user_data=kind)

    def val(self, kind, bits):
        self.seen[kind].add(bits)
        return self.table.get(kind, {}).get(str(bits), 0.0)

    def hook(self, uc, addr, size, kind):
        bits = uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff
        if kind == "tan":
            uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", struct.pack("<f", self.val("tan", bits)))[0])
        else:
            uc.mem_write(uc.reg_read(UC_X86_REG_RDX), struct.pack("<f", self.val("sin", bits)))
            uc.mem_write(uc.reg_read(UC_X86_REG_R8), struct.pack("<f", self.val("cos", bits)))
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)

    def lattice(self, size, counts, mode, n):
        e = self.e
        L = e.put(bytes(0x80))
        e.u.mem_write(L + 0x20, struct.pack("<3f3ii", *size, *counts, mode))
        if n:
            e.u.mem_write(L + 0x40, struct.pack("<iiQi", n, 0, e.put(bytes(12 * n)), n))
        return L

    def read(self, L):
        u = self.e.u
        size = struct.unpack("<3f3ii", bytes(u.mem_read(L + 0x20, 0x1c)))
        out = {"counts": list(size[3:6]), "mode": size[6]}
        for key, off in (("points", 0x40), ("handles", 0x58)):
            n, _, p = struct.unpack("<iiQ", bytes(u.mem_read(L + off, 16)))
            out[key] = list(struct.unpack("<%df" % (3 * n), bytes(u.mem_read(p, 12 * n)))) if n else []
        return out


def cases():
    out = []
    for _ in range(40):
        c = [R.randint(1, 4), R.randint(1, 3), R.randint(1, 3)]
        out.append({"kind": "rest", "size": [F(R.uniform(16, 512)) for _ in range(3)], "counts": c,
                    "mode": R.randint(0, 3)})
    for _ in range(120):
        ang = R.choice([F(R.uniform(-400, 400)), F(R.uniform(-90, 90)), F(R.uniform(-0.09, 0.09)), F(R.choice([90, -180, 45, 270]))])
        out.append({"kind": "bend", "size": [F(R.uniform(16, 512)) for _ in range(3)], "axis": R.randint(0, 1),
                    "angle": ang, "point": F(R.random()), "radius": R.choice([0.0, -1.0, F(R.uniform(8, 400))]),
                    "scales": R.choice([[1.0, 1.0, 1.0], [F(R.uniform(0.25, 3)) for _ in range(3)]])})
    return out


def main(table_path, path):
    table = json.load(open(table_path)) if os.path.exists(table_path) else {}
    em = Emu(table)
    res = []
    for c in cases():
        if c["kind"] == "rest":
            yz = (c["counts"][1] + 1) * (c["counts"][2] + 1)
            L = em.lattice(c["size"], c["counts"], c["mode"], (c["counts"][0] + 1) * yz)
            em.e.call(REST, L)
        else:
            L = em.lattice(c["size"], [0, 0, 0], 0, 0)
            sc = em.e.put(struct.pack("<3f", *c["scales"]))
            rb = struct.unpack("<I", struct.pack("<f", c["radius"]))[0]
            em.e.call(BEND, L, c["axis"], 0, 0, stack=(rb, sc), xmm={UC_X86_REG_XMM2: c["angle"], UC_X86_REG_XMM3: c["point"]})
        res.append({"case": c, "out": em.read(L)})
    seen = {k: sorted(v) for k, v in em.seen.items()}
    missing = sum(1 for k in seen for b in seen[k] if str(b) not in table.get(k, {}))
    with open(path, "w") as fh:
        json.dump({"args": seen, "cases": res}, fh, separators=(",", ":"))
    print("cases", len(res), "trig args", {k: len(v) for k, v in seen.items()}, "missing", missing)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

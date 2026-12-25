"""hammer.dll 20261112's tube builder FUN_180814510 in unicorn, called as CMapPath vf277 0x180810410 and CMapCable vf277
0x180a086d0 call it: (points, radius pairs, 0, 0, n, sides, flip, 0, 0, 0, 0, 1.0f, closed, &indices, &vertices, null…).
The expected outputs of web/src/lib/mesh/tube-f32.ts.

    python tube_emu.py <trig.json> <out.json>

V_sinf / V_cosf (the side table) and V_sincosf (0x180c042c0 inside the frames 0x180c19cd0) are tier0 imports on the
FMA3 path: hooked and answered from <trig.json> ({"sin"|"cos": {bits: value}}, crt-sincosf.ts); rerun until nothing is
missing (path_lattice_emu.py's Emu: dpps in hardware lane order, the identity quaternion / origin initialisers).
CUtlVector: count +0, memory +8, allocation count +0x10, flags +0x14.
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import path_lattice_emu as ple  # noqa: E402
import weld_emu  # noqa: E402
import capstone  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_RSP, UC_X86_REG_RIP  # noqa: E402

TUBE, CHKSTK = 0x180814510, 0x181593210
F, FB = ple.F, ple.FB
R = random.Random(41)
_CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)


def import_targets(u):
    """The two `call qword ptr [rip + …]` of the side-table loop (0x1808146a3 V_cosf, 0x1808146af V_sinf)."""
    out = {}
    for i in _CS.disasm(weld_emu.hpe.get_data(0x8146a0, 0x18), 0x1808146a0):
        if i.mnemonic == "call":
            slot = i.address + i.size + int(i.op_str.split("rip + ")[1].rstrip("]"), 16)
            out["cos" if not out else "sin"] = struct.unpack("<Q", bytes(u.mem_read(slot, 8)))[0]
    return out


class Emu(ple.Emu):
    def __init__(self, table):
        super().__init__(table)
        for kind, t in import_targets(self.e.u).items():
            self.e.u.hook_add(UC_HOOK_CODE, (lambda k: lambda uc, a, s, d: self.one(uc, k))(kind), begin=t, end=t)
        # __chkstk 0x181593210 (the side table's alloca) probes pages from the TEB's stack limit (gs:[0x10]); the
        # emulator's stack is mapped whole, so it only returns (x64 __chkstk leaves rsp to the caller)
        self.e.u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: self.ret0(uc), begin=CHKSTK, end=CHKSTK)

    def ret0(self, uc):
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)

    def one(self, uc, kind):
        bits = uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff
        uc.reg_write(UC_X86_REG_XMM0, FB(self.val(kind, bits)))
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)

    def tube(self, c):
        e = self.e
        pts = [x for p in c["points"] for x in p]
        P = e.put(struct.pack("<%df" % len(pts), *pts))
        Rd = e.put(struct.pack("<%df" % len(c["radii"]), *c["radii"]))
        idx, verts = e.put(bytes(0x18)), e.put(bytes(0x18))
        n = len(c["points"])
        e.call(TUBE, P, Rd, 0, 0, stack=(n, c["sides"], int(c["flip"]), 0, 0, 0, 0, FB(1.0), int(c["closed"]), idx, verts,
                                         0, 0, 0, 0, 0, 0))
        u, out = e.u, {}
        for key, vec, fmt, w in (("idx", idx, "i", 4), ("verts", verts, "f", 12)):
            k, _, p = struct.unpack("<iiQ", bytes(u.mem_read(vec, 16)))
            cnt = k * (3 if key == "verts" else 1)
            out[key] = list(struct.unpack("<%d%s" % (cnt, fmt), bytes(u.mem_read(p, cnt * 4)))) if k else []
        return out


def v3(s):
    return [F(R.uniform(-s, s)) for _ in range(3)]


def case(k):
    n = R.choice([2, 2, 3, 4, 5, 8, 12, 20])
    kind = k % 6
    if kind == 0:  # random walk
        p, pts = v3(500), []
        for _ in range(n):
            pts.append(p)
            p = [F(a + b) for a, b in zip(p, v3(80))]
    elif kind == 1:  # vertical (the normal against up)
        pts = [[F(10), F(-4), F(40 * i)] for i in range(n)]
    elif kind == 2:  # flat in xy
        pts = [[F(30 * i), F(R.uniform(-20, 20)), F(5)] for i in range(n)]
    elif kind == 3:  # a repeated point (a zero tangent)
        pts = [v3(100) for _ in range(n)]
        if n > 2:
            pts[1] = list(pts[0])
    elif kind == 4:  # a loop
        pts = [[F(100 * __import__("math").cos(i * 0.7)), F(100 * __import__("math").sin(i * 0.7)), F(3 * i)] for i in range(n)]
    else:  # tiny steps
        p, pts = v3(50), []
        for _ in range(n):
            pts.append(p)
            p = [F(a + b) for a, b in zip(p, v3(1e-3))]
    radii = []
    for _ in range(n):
        r = F(R.choice([1, 2.5, 8, R.uniform(0.1, 30)]))
        radii += [r, r if R.random() < 0.6 else F(R.uniform(0, 30))]
    sides = R.choice([3, 4, 5, 6, 6, 6, 8, 12, 16, 32]) if k % 7 else R.choice([0, 1, 2])
    if k % 11 == 0:
        n0 = 1
        pts, radii = pts[:n0], radii[:2 * n0]
    return {"points": pts, "radii": radii, "sides": sides, "flip": R.random() < 0.3, "closed": R.random() < 0.3}


def main(table_path, path):
    table = json.load(open(table_path)) if os.path.exists(table_path) else {}
    emu = Emu(table)
    res = []
    for k in range(240):
        c = case(k)
        c.update(emu.tube(c))
        res.append(c)
    seen = {k: sorted(v) for k, v in emu.seen.items()}
    missing = sum(1 for k in seen for b in seen[k] if str(b) not in table.get(k, {}))
    with open(path, "w") as fh:
        json.dump({"args": seen, "cases": res}, fh, separators=(",", ":"))
    print("cases", len(res), "trig args", {k: len(v) for k, v in seen.items()}, "missing", missing)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

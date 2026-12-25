"""hammer.dll 20261112's sphere / capsule tessellation for deformed model shapes in unicorn: 0x181261ae0(sphere, verts,
indices, 5, 12) and 0x181262250(capsule, verts, indices, 12, 2), the expected outputs of
web/src/lib/navgen/input/shape-tessellate.ts.

    python shape_tess_emu.py <sincos.json> <out.json>

tier0's V_sinf / V_cosf take the FMA3 path on the hardware, which unicorn cannot run: both are hooked and answer from
<sincos.json> ({"sin": {bits: value}, "cos": {...}}, written by the TS port crt-sincosf.ts, whose FMA path is checked
on its own). A first run with an empty table lists the arguments (they do not depend on the results).
Uses weld_emu.py's emulator (hammer + relocated tier0, fake g_pMemAlloc).
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_RSP, UC_X86_REG_RIP  # noqa: E402

SPHERE, CAPSULE = 0x181261ae0, 0x181262250
SIN_SLOT, COS_SLOT = 0x18169d128, 0x18169d130  # the IAT slots 0x181261d14 / 0x181261d21 call through
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
R = random.Random(3)


class Tess:
    def __init__(self, table):
        self.e = weld_emu.Emu()
        self.table, self.seen = table, {"sin": set(), "cos": set()}
        u = self.e.u
        for kind, slot in (("sin", SIN_SLOT), ("cos", COS_SLOT)):
            tgt = struct.unpack("<Q", bytes(u.mem_read(slot, 8)))[0]
            u.hook_add(UC_HOOK_CODE, self.hook, begin=tgt, end=tgt, user_data=kind)

    def hook(self, uc, addr, size, kind):
        bits = uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff
        self.seen[kind].add(bits)
        v = self.table.get(kind, {}).get(str(bits), 0.0)
        uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", struct.pack("<f", v))[0])
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)

    def run(self, fn, shape, a, b, nv0):
        e, u = self.e, self.e.u
        s = e.put(struct.pack("<%df" % len(shape), *shape))
        vv, iv = e.put(bytes(0x20)), e.put(bytes(0x20))
        if nv0:  # vertices already in the list: the indices start after them
            u.mem_write(vv, struct.pack("<iiQ", nv0, nv0, e.put(bytes(0x18 * nv0))))
        e.call(fn, s, vv, iv, a, stack=(b,))
        nv, _, vp = struct.unpack("<iiQ", bytes(u.mem_read(vv, 16)))
        ni, _, ip = struct.unpack("<iiQ", bytes(u.mem_read(iv, 16)))
        V = struct.unpack("<%df" % (6 * nv), bytes(u.mem_read(vp, 24 * nv)))
        I = struct.unpack("<%di" % ni, bytes(u.mem_read(ip, 4 * ni)))
        return {"verts": [V[k * 6 + j] for k in range(nv0, nv) for j in range(3)], "indices": list(I)}


def cases():
    out = []
    for _ in range(40):
        c = [F(R.uniform(-200, 200)) for _ in range(3)]
        out.append({"kind": "sphere", "shape": c + [F(R.uniform(0.5, 64))], "base": R.choice([0, 0, 7])})
        c2 = [F(R.uniform(-200, 200)) for _ in range(3)]
        out.append({"kind": "capsule", "shape": c + c2 + [F(R.uniform(0.5, 32))], "base": R.choice([0, 0, 7])})
    return out


def main(table_path, path):
    table = json.load(open(table_path)) if os.path.exists(table_path) else {}
    t = Tess(table)
    res = []
    for c in cases():
        fn, a, b = (SPHERE, 5, 12) if c["kind"] == "sphere" else (CAPSULE, 12, 2)
        res.append({"case": c, "out": t.run(fn, c["shape"], a, b, c["base"])})
    seen = {k: sorted(v) for k, v in t.seen.items()}
    missing = sum(1 for k in seen for b in seen[k] if str(b) not in table.get(k, {}))
    with open(path, "w") as fh:
        json.dump({"args": seen, "cases": res}, fh, separators=(",", ":"))
    print("cases", len(res), "sin/cos args", len(seen["sin"]), len(seen["cos"]), "missing", missing)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

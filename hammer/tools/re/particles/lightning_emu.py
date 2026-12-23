"""Run particles 20261124's C_OP_LightningSnapshotGenerator operate (vtable 0x180519c60 slot 34 = 0x18028c870, with
FUN_18028b3b0 / FUN_18028bf40 / FUN_180049100) in unicorn on random settings; writes the cases for
web/src/features/particle-sim/lightning-snapshot.test.ts.

    python lightning_emu.py <out.json> [cases]    (HAMMER_BINARIES = the folder holding particles / tier0 20261124)

- the collection float inputs are stubbed at FUN_1800360d0 (out[0] → the value, out+0x40 = 0: no TLS block to free);
- V_powf (IAT 0x180467868) runs natively: tier0 20261124 loaded with ctypes, its export (→ CRT powf 0x1802e5260, the
  FMA3 path on an FMA3 machine; unicorn has no FMA); UtlVectorMemory_Alloc / CalcNewAllocationCount are a bump heap; g_pMemAlloc frees
  are a ret;
- the particle manager DAT_180655c60's vf 0x150 (the snapshot fill) records the count and slots 0 (XYZ) / 10 (RADIUS);
  SetControlPointSnapshot 0x180036710 records its CP;
- each case may run twice on the same context (the pool and the next time carry over).
"""
import json, os, random, struct, sys
import pefile
from emu_base import BIN, F, Collection, call, put, u, SCR, IMP, HEAP
from unicorn import UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RIP, UC_X86_REG_RAX

import ctypes
from emu_base import xmm_f, set_xmm_f
_t0 = ctypes.WinDLL(os.path.join(BIN, "tier0_20261124.dll"))
V_powf = _t0.V_powf
V_powf.restype, V_powf.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]

from emu_base import P as PE
PE.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
RET = IMP + 0xa00
for e in PE.DIRECTORY_ENTRY_IMPORT:
    for i in e.imports: u.mem_write(i.address, struct.pack("<Q", RET))

BIG = 0x1_0000_0000
u.mem_map(BIG, 0x1000_0000)
heap = [BIG]


def ret(uc, val=None):
    sp = uc.reg_read(UC_X86_REG_RSP)
    uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0]); uc.reg_write(UC_X86_REG_RSP, sp + 8)
    if val is not None: uc.reg_write(UC_X86_REG_RAX, val)


def at_entry(addr, fn):
    u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: fn(uc), begin=addr, end=addr)


def imp(slot, fn):
    stub = IMP + 0x100 + 16 * imp.n; imp.n += 1
    u.mem_write(slot, struct.pack("<Q", stub)); at_entry(stub, fn)
imp.n = 0


def calc_count(uc):
    req = uc.reg_read(UC_X86_REG_R8) & 0xffffffff
    ret(uc, max(req, 2 * (uc.reg_read(UC_X86_REG_RCX) & 0xffffffff), 4))


def vec_alloc(uc):
    old, new, oldb = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9)
    at = heap[0]; heap[0] += (new + 0x1f) & ~0xf
    if old and oldb: uc.mem_write(at, bytes(uc.mem_read(old, min(oldb, new))))
    ret(uc, at)


imp(0x180467868, lambda uc: (set_xmm_f(0, V_powf(xmm_f(0), xmm_f(1))), ret(uc)))
imp(0x180467920, calc_count)
imp(0x180467930, vec_alloc)
imp(0x1804679b8, lambda uc: (_ for _ in ()).throw(RuntimeError("UtlVectorMemory_FailedAllocation")))
MA = SCR + 0x300
u.mem_write(0x180467980, struct.pack("<Q", MA))
u.mem_write(MA, struct.pack("<QQ", MA + 0x10, 0)); u.mem_write(MA + 0x10, struct.pack("<QQ", MA + 0x20, 0)); u.mem_write(MA + 0x20, struct.pack("<Q", RET) * 16)

OP, CTX, VALS, MGR = SCR + 0x2000, SCR + 0x400, SCR + 0x500, SCR + 0x600
INPUTS = {0x660: "rate", 0x1f8: "segments", 0x370: "offset", 0x4e8: "decay", 0xac8: "split", 0xc40: "rscale",
          0xdc0: "bdist", 0xf40: "boff", 0x7d8: "uvScale", 0x10b8: "twist", 0x950: "uvOffset", 0x1238: "r0",
          0x13b0: "r1", 0x1528: "pool"}
case = {}
rec = {}


def float_input(uc):
    out, inp = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX)
    name = INPUTS[inp - OP]
    k = list(INPUTS.values()).index(name)
    put(VALS + 4 * k, [case["in"][name]])
    rec.setdefault("order", []).append(name)
    uc.mem_write(out, struct.pack("<Q", VALS + 4 * k)); uc.mem_write(out + 0x40, bytes(8))
    ret(uc)


at_entry(0x1800360d0, float_input)


def fill(uc):
    n, slots = uc.reg_read(UC_X86_REG_R8) & 0xffffffff, uc.reg_read(UC_X86_REG_R9)
    s0, s10 = struct.unpack("<Q", uc.mem_read(slots, 8))[0], struct.unpack("<Q", uc.mem_read(slots + 80, 8))[0]
    n = n if n < 0x8000_0000 else n - 0x1_0000_0000
    rec["fills"].append({"n": n, "p": list(struct.unpack("<%dI" % (3 * max(n, 0)), uc.mem_read(s0, 12 * max(n, 0)))),
                         "r": list(struct.unpack("<%dI" % max(n, 0), uc.mem_read(s10, 4 * max(n, 0))))})
    ret(uc)


FILL = IMP + 0xe00
u.mem_write(0x180655c60, struct.pack("<Q", MGR)); u.mem_write(MGR, struct.pack("<Q", MGR + 0x10))
u.mem_write(MGR + 0x10 + 0x150, struct.pack("<Q", FILL)); at_entry(FILL, fill)
at_entry(0x180036710, lambda uc: (rec["cps"].append(uc.reg_read(UC_X86_REG_RDX) & 0xffffffff), ret(uc)))

col = Collection()
bits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]


def rnd_case(rng):
    ch = rng.choice
    seg = ch([0, 0.5, 1, 1, 2, 2, 3, 3, 4, 4.5, 5, -1, 9]) if rng.random() < 0.9 else 8
    big = seg >= 5
    return {
        "in": {"rate": ch([-1.0, 0.0, F(rng.uniform(0, 0.2))]), "segments": F(seg), "offset": F(rng.uniform(-60, 60)),
               "decay": F(rng.uniform(0, 1.2)), "split": F(0 if seg == 8 else rng.uniform(-0.1, 0.4 if not big else 0.08)),
               "rscale": F(ch([1.0, rng.uniform(0, 12), -1.0])), "bdist": F(ch([rng.uniform(0, 120), 0.0, 1e-5, 0.5])),
               "boff": F(rng.uniform(-1, 120)), "uvScale": F(rng.uniform(-2, 4)), "twist": F(rng.uniform(-2, 2)),
               "uvOffset": F(rng.uniform(-1, 1)), "r0": F(rng.uniform(0, 10)), "r1": F(rng.uniform(0, 10)),
               "pool": F(ch([-1.0, 0.0, 5.0, 50.0, 400.0, 2.7, 1e10]))},
        "start": [F(rng.uniform(-500, 500)) for _ in range(3)] if rng.random() < 0.85 else [0.0, 0.0, 0.0],
        "end": [F(rng.uniform(-500, 500)) for _ in range(3)],
        "same": rng.random() < 0.08, "scaleDist": rng.random() < 0.5, "scaleOff": rng.random() < 0.5,
        "behavior": rng.randrange(2), "seed": rng.randrange(0x1000), "counter": rng.randrange(6000),
        "time": F(rng.uniform(0.01, 3)), "max": ch([0, 3, 50, 1000, 5000]), "cps": [rng.randrange(-1, 66), 2, 5],
        "next0": ch([None, None, 0.5]), "pool0": ch([-1, -1, 30]), "again": rng.random() < 0.3,
    }


def run(c):
    global case
    case = c
    if c["same"]: c["end"] = list(c["start"])
    u.mem_write(OP, bytes(0x1700))
    u.mem_write(OP + 0x1e8, struct.pack("<iii", *c["cps"]))
    u.mem_write(OP + 0xdb8, bytes([c["scaleDist"]])); u.mem_write(OP + 0xf38, bytes([c["scaleOff"]]))
    u.mem_write(OP + 0x1230, struct.pack("<i", c["behavior"]))
    col.__init__()
    col.cp(2, c["start"]); col.cp(5, c["end"])
    u.mem_write(col.BASE + 0x7c, struct.pack("<i", c["max"]))
    u.mem_write(col.BASE + 0x910, struct.pack("<ii", c["counter"], c["seed"]))
    u.mem_write(CTX, struct.pack("<QIi", 0x1234, 0x800000 if c["next0"] is None else bits(c["next0"]), c["pool0"]))
    outs = []
    for t in [c["time"]] + ([F(c["time"] + 0.25)] if c["again"] else []):
        rec.clear(); rec["fills"] = []; rec["cps"] = []
        col.time(t)
        heap[0] = BIG
        call(0x18028c870, OP, col.BASE, 0, CTX)
        nxt, pool = struct.unpack("<Ii", u.mem_read(CTX + 8, 8))
        outs.append({"t": t, "fills": rec["fills"], "cps": rec["cps"], "order": rec.get("order", []), "next": nxt, "pool": pool,
                     "counter": struct.unpack("<i", u.mem_read(col.BASE + 0x910, 4))[0]})
    c["out"] = outs
    return c


if __name__ == "__main__":
    rng = random.Random(20261124)
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    cases = [run(rnd_case(rng)) for _ in range(n)]
    json.dump(cases, open(sys.argv[1], "w"))
    print(n, "cases;", sum(len(o["fills"]) for c in cases for o in c["out"]), "fills; max points",
          max((f["n"] for c in cases for o in c["out"] for f in o["fills"]), default=0))

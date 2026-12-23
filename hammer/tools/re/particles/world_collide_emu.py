"""Run particles 20261124's C_OP_WorldCollideConstraint in unicorn: context init 0x1800ed1d0, prepare (vf 0x110 =
0x1800ed270 → plane cache 0x1800ecc90 / trace 0x1800ec9b0) and apply (vf 0x118 = 0x1800ed2c0); writes the vectors for
web/src/features/particle-sim/constraints-world.test.ts.

    python world_collide_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

The collection's query (+0x1d8) is a fake object whose vf 0x20 (TraceLine) is a hook: it records start / end and
answers from a scripted list (fraction, normal) into the result (+0xac, +0x90..+0x98). Each case runs 1..30 prepares
(CP 0 moving between them), dumps lane 0 of every slot's hit / normal, the flags and the counts, then the apply on a
random particle set.
"""
import json, random, struct, sys, pefile
from emu_base import F, Collection, call, put, get, u, SCR, IMP
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RDX, UC_X86_REG_R8

OP, CTX, QUERY, QVT = SCR + 0x1000, SCR + 0x4000, SCR + 0x100, SCR + 0x200
HOOK = IMP + 0x800
u.mem_write(QUERY, struct.pack("<Q", QVT)); u.mem_write(QVT + 0x20, struct.pack("<Q", HOOK))
script, calls = [], []


def trace(uc, a, s, d):
    sp = uc.reg_read(UC_X86_REG_RSP)
    st = struct.unpack("<3f", uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 12))
    en = struct.unpack("<3f", uc.mem_read(uc.reg_read(UC_X86_REG_R8), 12))
    res = struct.unpack("<Q", uc.mem_read(sp + 0x40, 8))[0]
    frac, n = script[len(calls)]
    calls.append([list(st), list(en)])
    uc.mem_write(res + 0xac, struct.pack("<f", frac)); uc.mem_write(res + 0x90, struct.pack("<3f", *n))


u.hook_add(UC_HOOK_CODE, trace, begin=HOOK, end=HOOK)
# g_pMemAlloc (data import 0x180467980): the result's destructor frees through vf 1 (0x1800d06a0); a ret here
MA = SCR + 0x300
u.mem_write(0x180467980, struct.pack("<Q", MA)); u.mem_write(MA, struct.pack("<QQQ", MA + 0x10, 0, MA + 0x20))
u.mem_write(MA + 0x28, struct.pack("<Q", IMP + 0x900))
# the result's init (0x18037eb60) calls tier0 (V_strncpy ...) through the IAT: every import a bare ret
from emu_base import P as PE
PE.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
for e in PE.DIRECTORY_ENTRY_IMPORT if hasattr(PE, "DIRECTORY_ENTRY_IMPORT") else []:
    for i in e.imports:
        if i.address != 0x180467980: u.mem_write(i.address, struct.pack("<Q", IMP + 0xa00))
random.seed(29)
out = []
for case in range(120):
    col = Collection()
    u.mem_write(col.BASE + 0x1d8, struct.pack("<Q", QUERY))
    u.mem_write(CTX, bytes(0x2200)); u.mem_write(OP, bytes(0x400))
    call(0x1800ed1d0, OP, col.BASE, CTX)
    preps = random.choice([1, 1, 2, 5, 30])
    script.clear(); calls.clear()
    for _ in range(26 + preps):
        fr = random.choice([1.0, 1.5, F(random.uniform(0, 1)), F(random.uniform(0, 0.999)), 0.0])
        if case % 6 == 0: fr = random.choice([1.0, 2.0])
        if case % 6 == 3 and random.random() < 0.9: fr = 1.0
        n = [F(random.uniform(-1, 1)) for _ in range(3)]
        script.append((F(fr), n))
    cps = []
    for k in range(preps):
        p = [F(random.uniform(-500, 500)) for _ in range(3)]
        if k and random.random() < 0.5: p = cps[-1]
        cps.append(p); col.cp(0, p)
        call(0x1800ed270, OP, col.BASE, CTX)
    count, made, cycle = struct.unpack("<iii", u.mem_read(CTX + 0x2150, 12))
    flags = list(u.mem_read(CTX + 0x216c, 27))
    lane0 = lambda base: [list(struct.unpack("<9f", u.mem_read(base + 0x30 * i, 0x24))[::4]) for i in range(27)]
    hits, nrm = lane0(CTX + 0xf60), lane0(CTX + 0x1710)
    n = random.choice([1, 3, 4, 7, 12])
    blocks = (n + 3) // 4
    c0 = cps[-1]
    xyz = [[F(c0[k] + random.uniform(-1200, 1200)) for k in range(3)] for _ in range(4 * blocks)]
    rad = [F(random.choice([0.0, random.uniform(0, 50)])) for _ in range(4 * blocks)]
    ax = col.attr(0, 3, xyz); col.attr(3, 1, rad)
    u.mem_write(col.BASE + 0x74, struct.pack("<i", 4 * blocks))
    PCTX = SCR + 0x8000
    u.mem_write(PCTX, struct.pack("<iiQQ", 0, blocks, 0, CTX))
    r = call(0x1800ed2c0, OP, col.BASE, PCTX) & 0xff
    out.append({"cps": cps, "script": [[f, n_] for f, n_ in script[:len(calls)]], "calls": calls[:], "count": count,
                "made": made, "cycle": cycle, "flags": flags, "hits": hits, "nrm": nrm, "xyz": xyz, "rad": rad,
                "out": col.read_attr(ax, 3, 4 * blocks), "ret": r})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(c["ret"] for c in out), sum(len(c["calls"]) for c in out))

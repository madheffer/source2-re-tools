"""Run particles 20261124's C_OP_WorldTraceConstraint apply (vf 0x118 = 0x1800ee320 → kill body 0x1800fbc80 / no-kill
body 0x1800fe0e0) in unicorn on random particle sets; writes the vectors for
web/src/features/particle-sim/constraints-world-trace.test.ts.

    python world_trace_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

- the collection's query (+0x1d8) is a fake object: vf 0x20 (TraceLine) records start / end and answers from a scripted
  list (fraction +0xac, normal +0x90); vf 0xa0 / 0xa8 / 0xb0 answer 0 / false as CParticleSystemQueryHammerMapDoc does;
- the per-particle float inputs are stubbed at their fills (FUN_1800e7250 bounce / slide / random dir / radius scale,
  FUN_18005ac70 stop speed): 4 floats a block; the event lists (FUN_180037210 / FUN_1800372f0) get a scratch buffer;
- the plane caches (root collection +0xc8 + 8·mode) come from a fake g_pMemAlloc; the thread random stream is seeded
  (FUN_18000d4e0) before every case; both rsqrtps run natively;
- each case runs 1..3 applies on the same collection (the cache carries over, time and CP move between them).
"""
import json, random, struct, sys, pefile
from emu_base import F, Collection, call, native_sse, put, get, u, SCR, IMP, TLS, HEAP
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RCX, UC_X86_REG_RIP, UC_X86_REG_RAX

for a, src, dst in ((0x1800fc93a, 1, 0), (0x1800fd4b8, 2, 1), (0x1800fedda, 1, 0), (0x1800ff8eb, 2, 1)):
    native_sse(a, 0x52, src, dst)
OP, PCTX, CTX, QUERY, QVT, ZERO = SCR + 0x1000, SCR + 0x3000, SCR + 0x3100, SCR + 0x100, SCR + 0x200, IMP + 0xc00
INPUTS, EVBUF, CACHES = SCR + 0x4000, SCR + 0x8000, HEAP + 0x80_0000
u.mem_write(ZERO, b"\x31\xc0\xc3")  # xor eax, eax; ret
HOOK = IMP + 0x800
u.mem_write(QUERY, struct.pack("<Q", QVT))
for vf in range(0, 0x300, 8): u.mem_write(QVT + vf, struct.pack("<Q", ZERO))
u.mem_write(QVT + 0x20, struct.pack("<Q", HOOK))
script, calls = [], []


def trace(uc, a, s, d):
    sp = uc.reg_read(UC_X86_REG_RSP)
    st = struct.unpack("<3f", uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 12))
    en = struct.unpack("<3f", uc.mem_read(uc.reg_read(UC_X86_REG_R8), 12))
    res = struct.unpack("<Q", uc.mem_read(sp + 0x40, 8))[0]
    frac, n = script[len(calls) % len(script)]
    calls.append([list(st), list(en)])
    uc.mem_write(res + 0xac, struct.pack("<f", frac)); uc.mem_write(res + 0x90, struct.pack("<3f", *n))


u.hook_add(UC_HOOK_CODE, trace, begin=HOOK, end=HOOK)
# g_pMemAlloc (0x180467980): vf 1 allocates the plane caches, vf 3 frees (a ret)
MA, ALLOC = SCR + 0x300, IMP + 0xb00
u.mem_write(0x180467980, struct.pack("<Q", MA))
u.mem_write(MA, struct.pack("<QQQQQQQQ", MA + 0x10, 0, MA + 0x20, 0, 0, ALLOC, 0, IMP + 0x900))
heap = [CACHES]


def alloc(uc, a, s, d):
    at = heap[0]; heap[0] += 0x2200
    uc.mem_write(at, bytes(0x2200)); uc.reg_write(UC_X86_REG_RAX, at)


u.hook_add(UC_HOOK_CODE, alloc, begin=ALLOC, end=ALLOC)
from emu_base import P as PE
PE.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
for e in PE.DIRECTORY_ENTRY_IMPORT if hasattr(PE, "DIRECTORY_ENTRY_IMPORT") else []:
    for i in e.imports:
        if i.address != 0x180467980: u.mem_write(i.address, struct.pack("<Q", IMP + 0xa00))


def skip(addr, fn):
    def h(uc, a, s, d):
        fn(uc); uc.reg_write(UC_X86_REG_RIP, a + 5)
    u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)


def stream(k):
    def w(uc):
        rc = uc.reg_read(UC_X86_REG_RCX)
        uc.mem_write(rc, struct.pack("<QI", INPUTS + 0x400 * k, 1)); uc.mem_write(rc + 0x40, bytes(8))
    return w


def evlist(k):
    def w(uc):
        rc = uc.reg_read(UC_X86_REG_RCX)
        uc.mem_write(rc, struct.pack("<QIIII", EVBUF + 0x1000 * k, 0x100, 0, 0, 0)); uc.mem_write(rc + 0x18, bytes(0x18))
    return w


for base, fills, stop, evs, dtor in ((0, (0x1800fbe49, 0x1800fbe6c, 0x1800fbe8f, 0x1800fbeb2), 0x1800fbf15,
                                      (0x1800fc0c2, 0x1800fc0d7, 0x1800fc0ec, 0x1800fc101), (0x1800fdd7e, 0x1800fdd8a, 0x1800fdd96, 0x1800fdda2)),
                                     (1, (0x1800fe2ae, 0x1800fe2d1, 0x1800fe2f4, 0x1800fe317), 0x1800fe37e,
                                      (0x1800fe559, 0x1800fe56e, 0x1800fe583, 0x1800fe598), (0x1801001b5, 0x1801001c1, 0x1801001cd, 0x1801001d9))):
    for k, a in enumerate(fills): skip(a, stream(k))
    skip(stop, stream(4))
    for k, a in enumerate(evs): skip(a, evlist(k))
    for a in dtor: skip(a, lambda uc: None)
u.mem_write(TLS + 0x198c, b"\x01")
random.seed(41)
R = lambda a, b: F(random.uniform(a, b))
out = []
for case in range(160):
    col = Collection(); heap[0] = CACHES
    u.mem_write(col.BASE + 0x1d8, struct.pack("<Q", QUERY))
    call(0x18000d4e0)  # the thread stream's seed
    mode = random.choice([0, 1, 2, 3, 3])
    kill, killB = random.random() < 0.4, random.random() < 0.5
    stick = random.choice([19, 19, 17])
    ent = random.choice([19, 44]) if stick != 19 else 19
    events = random.choice([0, 0, 4, 8, 0x20, 0x24, 0x2c])
    u.mem_write(OP, bytes(0xa10))
    o = dict(cp=0, off=[R(-20, 20) for _ in range(3)] if random.random() < 0.3 else [0.0, 0.0, 0.0], tol=F(random.choice([5, 0, 50])),
             retest=F(random.choice([-1, 0, 0.05])), cs=F(random.choice([24, 0, 1e6, 200])), maxT=F(random.choice([100, 1, 2, 0])),
             rs=0, minSpeed=F(random.choice([-1, 0, 50, 500])), decay=random.random() < 0.3, setN=random.random() < 0.5,
             worldOnly=random.random() < 0.3, kill=kill, killB=killB, stick=stick, ent=ent, mode=mode, events=events)
    put(OP + 0x1e4, o["off"]); put(OP + 0x284, [o["tol"], o["retest"]]); put(OP + 0x290, [o["cs"], o["maxT"]])
    for at, v in ((0x27c, o["worldOnly"]), (0x878, o["decay"]), (0x879, kill), (0x880, killB), (0x881, o["setN"])): u.mem_write(OP + at, bytes([v]))
    put(OP + 0x87c, [o["minSpeed"]])
    u.mem_write(OP + 0x884, struct.pack("<i", stick)); u.mem_write(OP + 0xa00, struct.pack("<ii", ent, 19))
    u.mem_write(OP + 0x1f0, struct.pack("<i", mode))
    u.mem_write(col.BASE + 0x8b4, struct.pack("<I", events))
    n = random.choice([4, 8, 12, 16])
    blocks = n // 4
    cp0 = [R(-300, 300) for _ in range(3)]
    spread = random.choice([50, 300, 900])
    xyz = [[F(cp0[k] + random.uniform(-spread, spread)) for k in range(3)] for _ in range(n)]
    prev = [[F(x + random.choice([0.0, random.uniform(-40, 40), random.uniform(-300, 300)])) for x in p] for p in xyz]
    life = [R(0.5, 3) for _ in range(n)]
    rad = [F(random.choice([0.0, random.uniform(0, 30)])) for _ in range(n)]
    nrm = [[R(-1, 1) for _ in range(3)] for _ in range(n)]
    sv = [[0.0, 0.0, 0.0] if random.random() < 0.6 else [R(-500, 500) for _ in range(3)] for _ in range(n)]
    entv = [random.choice([0, 0, 0, 7]) for _ in range(n)]
    a45 = [random.choice([0, 0, 0x10000, 5]) for _ in range(n)]
    lit = lambda: random.random() < 0.6
    bo = F(random.choice([0, 0.5, 1])); sl = F(random.choice([0, 0, 0.3])); rd = F(random.choice([0, 0, 0.4])); rsc = F(random.choice([1, 0, 2]))
    st = F(random.choice([-1, 0, 30, 1e4]))
    ins = [[bo if lit() else R(0, 1) for _ in range(n)], [sl if lit() else R(0, 1) for _ in range(n)], [rd if lit() else R(0, 1) for _ in range(n)],
           [rsc if lit() else R(0, 2) for _ in range(n)], [st if lit() else R(-10, 100) for _ in range(n)]]
    for k in range(5): put(INPUTS + 0x400 * k, ins[k])
    ax = col.attr(0, 3, xyz); ap = col.attr(2, 3, prev); al = col.attr(1, 1, life); col.attr(3, 1, rad); an = col.attr(21, 3, nrm)
    asv = col.attr(17, 3, sv) if stick == 17 else None
    if ent == 44:
        u.mem_write(col.BASE + 0x2d8 + 8 * 44, struct.pack("<Q", col.next)); u.mem_write(col.BASE + 0x460 + 44, bytes([4]))
        aent = col.next; u.mem_write(aent, struct.pack("<%dQ" % n, *entv)); col.next += 8 * n + 0x100
    u.mem_write(col.BASE + 0x2d8 + 8 * 45, struct.pack("<Q", col.next)); u.mem_write(col.BASE + 0x460 + 45, bytes([4]))
    a45at = col.next; u.mem_write(a45at, struct.pack("<%dI" % n, *a45)); col.next += 4 * n + 0x100
    u.mem_write(col.BASE + 0x74, struct.pack("<i", n))
    script.clear(); calls.clear()
    for _ in range(400):
        fr = random.choice([1.0, 1.0, R(0, 1), R(0, 0.3), 0.0, 1.5])
        v = [R(-1, 1) for _ in range(3)]
        script.append((F(fr), v))
    steps = []
    t, dt = R(0, 5), F(random.choice([1 / 60, 0.1, random.uniform(0.001, 0.05)]))
    for s in range(random.choice([1, 1, 2, 3])):
        cp = cp0 if s == 0 or random.random() < 0.5 else [F(c + random.uniform(-30, 30)) for c in cp0]
        col.cp(0, cp); put(col.BASE + 0x50, [t]); put(col.BASE + 0x64, [dt])
        u.mem_write(PCTX, struct.pack("<iiiiQ", 0, blocks, n, 0, CTX)); u.mem_write(CTX, struct.pack("<ii", 0, mode))
        c0 = len(calls)
        r = call(0x1800ee320, OP, col.BASE, PCTX) & 0xff
        steps.append({"t": t, "dt": dt, "cp": cp, "ret": r, "calls": calls[c0:], "xyz": col.read_attr(ax, 3, n),
                      "prev": col.read_attr(ap, 3, n), "life": col.read_attr(al, 1, n), "nrm": col.read_attr(an, 3, n),
                      "sv": col.read_attr(asv, 3, n) if asv else None,
                      "ent": list(struct.unpack("<%dQ" % n, u.mem_read(aent, 8 * n))) if ent == 44 else None,
                      "a45": list(struct.unpack("<%dI" % n, u.mem_read(a45at, 4 * n)))})
        t = F(t + dt)
    out.append({"o": o, "n": n, "xyz": xyz, "prev": prev, "life": life, "rad": rad, "nrm": nrm, "sv": sv, "ent": entv, "a45": a45,
                "ins": ins, "script": [[f, v] for f, v in script[:min(len(calls), len(script))]], "steps": steps})
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(s["ret"] for c in out for s in c["steps"]), sum(len(s["calls"]) for c in out for s in c["steps"]))

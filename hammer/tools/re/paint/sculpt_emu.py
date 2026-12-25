"""hammer.dll 20261112's displacement brush ops in unicorn: the expected outputs of web/src/lib/mesh/sculpt-ops.ts.

- 0x180188a80 push, 0x180188e60 erase, 0x180189b40 flatten, 0x180189f80 move, 0x18018a8e0 pinch, 0x18018aea0 inflate,
  0x18018b2b0 extents and the sample loop of 0x180189310 (smooth, one iteration); the table comes from 0x1801866d0.
- Mocked: the corner cache 0x180aa0870 (its A / B / C grids), the displaced grid 0x180d03d80, its write 0x180d082f0,
  the level 0x180d03c30, the smoothed target 0x180cf7760 and the allocator imports.

python tools/re/paint/sculpt_emu.py   (writes web/src/lib/mesh/sculpt-ops.vectors.json; outputs are float32 bits)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lights"))
from hammer_emu import HammerEmu, f32  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RAX, UC_X86_REG_R8, UC_X86_REG_R9  # noqa: E402

N = 9
e = HammerEmu()
u = e.u
G = {}
q = lambda uc, a: struct.unpack("<Q", uc.mem_read(a, 8))[0]
slot = lambda uc, k: q(uc, uc.reg_read(UC_X86_REG_RSP) + 8 * k)  # argument k (1-based) at the entry


def mock(addr, fn):
    def h(uc, a, size, data):
        r = fn(uc)
        uc.reg_write(UC_X86_REG_RAX, r or 0)
        e._ret(uc)
    u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)


def cache(uc):
    for p, k in ((uc.reg_read(UC_X86_REG_R8), "A"), (uc.reg_read(UC_X86_REG_R9), "B"), (slot(uc, 5), "C")):
        if p:
            uc.mem_write(p, struct.pack("<Q", G[k]))
    return N


def displaced(uc):
    uc.mem_write(slot(uc, 5), G["cur"])
    return N


def write(uc):
    G["out"] = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_R8), 12 * N))


mock(0x180aa0870, cache)
mock(0x180d03d80, displaced)
mock(0x180d082f0, write)
mock(0x180d03c30, lambda uc: 2)  # (2^1 + 1)^2 = 9 samples
mock(0x180cf7760, lambda uc: uc.mem_write(uc.reg_read(UC_X86_REG_R9), G["tgt"]))


def imp(slot_addr, fn):
    def h(uc):
        uc.reg_write(UC_X86_REG_RAX, fn(uc) or 0)
        e._ret(uc)
    u.mem_write(slot_addr, struct.pack("<Q", e._stub(h)))


imp(0x18169d8e8, lambda uc: uc.reg_read(UC_X86_REG_R8))  # CalcNewAllocationCount: the count asked for
imp(0x18169d8f0, lambda uc: e.malloc(uc.reg_read(UC_X86_REG_R8)))  # UtlVectorMemory_Alloc
free = e._stub(lambda uc: e._ret(uc))
e.img = e.read(e.base, len(e.img))

r = random.Random(28)
pick = lambda a, b: f32(r.uniform(a, b))
unit = lambda: (lambda v: [f32(c / max(1e-9, sum(x * x for x in v) ** 0.5)) for c in v])([r.gauss(0, 1) for _ in range(3)])
OPS = ["push", "erase", "flatten0", "flatten1", "flatten2", "move", "pinch", "inflate", "extents", "smooth", "smoothN"]


def case(op):
    R = pick(8, 300)
    c = [pick(-3000, 3000) for _ in range(3)]
    near = lambda o, d: [f32(x + r.uniform(-d, d)) for x in o]
    B = [near(c, R * 0.7) for _ in range(N)]
    A = [near(b, R * 0.3) for b in B]
    if op == "erase":
        A[0] = near(B[0], 0.2)
    return dict(op=op, R=R, centre=c, lut=[pick(0, 1) for _ in range(4)], s=pick(-0.1, 1.2), bf=unit() if r.random() < 0.6 else [0.0] * 3,
                N=unit(), T=near(c, R), k=pick(-R / 4, R), P0=near(c, R / 2), A=A, B=B, C=[unit() for _ in range(N)],
                cur=[b if i == 0 else near(b, R * 0.2) for i, b in enumerate(B)], tgt=[near(b, R * 0.2) for b in B])


def run(c):
    e.fresh()
    # g_pMemAlloc: slot -> &object -> vtable (free at +0x18)
    vt = e.put(struct.pack("<4Q", 0, 0, 0, free))
    u.mem_write(0x18169d938, struct.pack("<Q", e.put(struct.pack("<Q", e.put(struct.pack("<Q", vt))))))
    fl = lambda rows: struct.pack("<%df" % (3 * len(rows)), *[x for v in rows for x in v])
    for k in "ABC":
        G[k] = e.put(fl(c[k]))
    G["cur"], G["tgt"], G["out"] = fl(c["cur"]), fl(c["tgt"]), None
    sc = e.put(bytes(0x900))
    l = c["lut"]
    e.call(0x1801866d0, [sc], [("f", l[3])], {1: l[0], 2: l[1], 3: l[2]})
    h, mesh = e.put(struct.pack("<4I", 1, 0, 1, 0)), e.put(bytes(0x40))
    v = lambda x: e.putf(*x)
    F = lambda x: ("f", x)
    a, op, R, s, bf = [sc, mesh, h, v(c["centre"])], c["op"], F(c["R"]), F(c["s"]), v(c["bf"])
    if op == "push": e.call(0x180188a80, a, [R, s, v(c["N"]), bf])
    elif op == "erase": e.call(0x180188e60, a, [R, s, bf])
    elif op.startswith("flatten"): e.call(0x180189b40, a, [R, s, v(c["N"]), v(c["T"]), F(c["k"]), 0, int(op[-1]), bf])
    elif op == "move": e.call(0x180189f80, a, [R, s, v(c["T"]), bf])
    elif op == "pinch": e.call(0x18018a8e0, a, [R, s, F(c["k"]), v(c["N"]), v(c["P0"]), bf])
    elif op == "inflate": e.call(0x18018aea0, a, [R, s, F(c["k"]), bf])
    elif op == "extents":
        mm = e.putf(0.0, 0.0)
        e.call(0x18018b2b0, a, [R, v(c["N"]), v(c["T"]), mm, mm + 4])
        G["out"] = e.read(mm, 8)
    else:
        vec = e.put(struct.pack("<IIQ", 1, 0, h))
        n = v(c["N"] if op == "smoothN" else [0.0] * 3)
        e.call(0x180189310, [sc, mesh, vec, 1], [s, v(c["centre"]), R, bf, n])
    c["out"] = list(struct.unpack("<%dI" % (len(G["out"]) // 4), G["out"]))
    return c


out = [run(case(OPS[k % len(OPS)])) for k in range(6 * len(OPS))]
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "lib", "mesh", "sculpt-ops.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
print(len(out), "cases")

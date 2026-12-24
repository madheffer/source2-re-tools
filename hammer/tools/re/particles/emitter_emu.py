"""Run particles 20261124's emitters in unicorn: C_OP_ContinuousEmitter (post-load 0x180104b70, emit 0x180106c40, restart
0x180104e00), C_OP_InstantaneousEmitter (0x180104690, 0x180103690) and C_OP_MaintainEmitter (0x18010ae50, 0x180109560), each
over a run of steps of random length on a fake collection, with a restart in place (0x18003ff50 mode 0) in some.
Writes the inputs and what each step left (new particles' creation time bits, draws) for emitters.test.ts.

    python emitter_emu.py <out.json> [cases per class] [seed] [events]

`events`: the two that can wait for the parent's particles (m_flInitFromKilledParentParticles, m_bInitFromKilledParentParticles),
each step an event of some of them, and the instantaneous one with a parent's scale or a snapshot (with times or without).
"""
import json, sys
from init_emu import *

CTXE, OUTP, DEF2 = SEED + 0x800, SEED + 0xc00, DEF
CLS = {"Continuous": (0x1804e6cd0, 0x180106c40, 0x180104de0, 0x180104e00), "Instantaneous": (0x1804e6990, 0x180104690, 0x180103660, 0x180103690),
       "Maintain": (0x1804e6b00, 0x18010ae50, 0x180109510, 0x180109560)}
MAX = 400
PARENT, GRP, SNAP = HEAP + 0x80_0000, SCR + 0xb00, HEAP + 0x81_0000


def more(k, c):
    """A parent, an event's flags, a snapshot."""
    B = c.BASE; k["parent"] = [R.randint(0, 40) for _ in range(8)]
    u.mem_write(PARENT, bytes(0x1000)); u64(PARENT, 0x1804d4530); u64(B + 0x28, PARENT)
    u64(0x180655c60, GRP); u64(GRP, GRP + 0x10); u64(GRP + 0x10 + 0x120, 0x1800b2400)
    if k["cls"] == "Continuous": k["event"] = 1; byte(OBJ + 0x658, 1); i32(OBJ + 0x65c, 2)
    elif R.random() < 0.5: k["event"] = F(R.choice([1, 1, 2, 0.5, R.uniform(0.1, 3)])); put(OBJ + 0x4d8, [k["event"]]); i32(OBJ + 0x4dc, 2)
    elif R.random() < 0.5: k["parentScale"] = R.choice([lambda a: fin(a, -0.5, 2), lambda a: fin(a, 1, 1)])(OBJ + 0x4e0)
    else:
        n = R.randint(0, 30); at = sorted(F(R.uniform(0, 0.4)) for _ in range(n)) if R.random() < 0.7 else None; k["snapshot"] = dict(count=n, times=at); s = SNAP + 0x100
        i32(OBJ + 0x65c, 3); byte(c.MAP + 3, 3); u64(c.CPS + 0xe0 * 3 + 0x78, SNAP); u64(SNAP, s); u.mem_write(s, bytes(0x1000)); i32(s + 0x9e0, n); i32(s + 0xa08, 0 if at else -1)
        if at: u64(s + 0x28, s + 0x800 + 0x400); u64(s + 0x3a8, 4); put(s + 0xc00, at)
    if k["cls"] == "Instantaneous" and "parentScale" not in k: put(OBJ + 0x4e0 + 0x18, [-1.0]); put(OBJ + 0x4e0 + 0xfc, [1.0])


def fin(at, lo, hi, age=False):
    """A float input: a literal, a varying random, or (age) one going from a value to 0 with the collection's age."""
    ty = R.choice([0, 0, 2]) if not age or R.random() < 0.6 else 4
    f = dict(type=ty, map=2 if ty == 4 else 0, literal=F(R.uniform(lo, hi)), rmin=F(R.uniform(lo, hi)), rmax=F(R.uniform(lo, hi)), in1=F(R.uniform(0.2, 1)), out0=F(R.uniform(lo, hi)), out1=R.choice([0.0, F(hi)]))
    u.mem_write(at, bytes(0x178)); i32(at + 0x10, ty, f["map"]); put(at + 0x18, [f["literal"]]); put(at + 0x74, [f["rmin"], f["rmax"]])
    put(at + 0xfc, [1.0, 0.0, f["in1"], f["out0"], f["out1"]]); i32(at + 0x84, 1, -2)
    return f


def zero(at):
    u.mem_write(at, bytes(0x178)); i32(at + 0x88, -2); put(at + 0xfc, [1.0])
    return dict(type=0, map=0, literal=0.0, rmin=0.0, rmax=0.0, in1=0.0, out0=0.0, out1=0.0)


def one(cls, events=False):
    vt, emit, init, reset = CLS[cls]
    c = Collection(); B = c.BASE
    u.mem_write(TLS + 0x198c, b"\x01"); u64(TLS + 0x1980, ARENA); u64(ARENA, POOL); u64(ARENA + 8, 0x4_0000); u64(ARENA + 16, 0); u64(ARENA + 0x18, POOL); u64(ARENA + 0x20, POOL + 0x4_0000)
    ver = R.choice([1, 14]); u.mem_write(DEF, bytes(0x400)); i32(DEF + 8, ver); u64(DEFP, DEF); u64(B + 0x18, DEFP); u.mem_write(B + 0x800, bytes(0x200))
    seed = R.randint(0, 4095); i32(B + 0x910, 0, seed, 0); i32(B + 0x7c, MAX); i32(B + 0x74, 0, 0)
    at = c.attr(8, 1, [0.0] * MAX); u.mem_write(OBJ, bytes(0x2000)); u64(OBJ, vt); u.mem_write(CTXE, bytes(0x100))
    k = dict(cls=cls, version=ver, seed=seed, steps=[])
    if cls == "Continuous":
        k.update(rate=fin(OBJ + 0x4d8, 5, 300, True), duration=R.choice([zero, lambda a: fin(a, 0.1, 0.8)])(OBJ + 0x1e8), start=R.choice([zero, zero, lambda a: fin(a, 0, 0.3)])(OBJ + 0x360),
                 scale=F(R.choice([0, 0, R.uniform(0, 2)])), perParent=F(R.choice([0, 0, R.uniform(0, 2)])), limit=R.choice([0, 0, 7]), first=R.random() < 0.3, endOut=F(R.choice([0, 0, R.uniform(0.2, 1)])))
        put(OBJ + 0x650, [k["scale"], k["perParent"]]); i32(OBJ + 0x660, -1); i32(OBJ + 0x670, k["limit"]); byte(OBJ + 0x674, k["first"]); put(OBJ + 0x194, [k["endOut"]])
        call(0x180104b70, OBJ, DEF)
    elif cls == "Instantaneous":
        k.update(count=fin(OBJ + 0x1e8, 1, 60), start=R.choice([zero, lambda a: fin(a, 0, 0.3)])(OBJ + 0x360), perFrame=R.choice([3, 10, 60]))
        i32(OBJ + 0x658, k["perFrame"], -1)
    else:
        k.update(count=fin(OBJ + 0x1e8, 1, 60), start=F(R.choice([0, R.uniform(0, 0.3)])), duration=R.choice([zero, lambda a: fin(a, 0.1, 0.8)])(OBJ + 0x368), rate=F(R.choice([-1, R.uniform(5, 200)])), atOnce=R.random() < 0.5)
        put(OBJ + 0x360, [k["start"]]); put(OBJ + 0x4e0, [k["rate"]]); i32(OBJ + 0x4e4, -1)
        byte(OBJ + 0x4f0, k["atOnce"]); k["scale"] = fin(OBJ + 0x4f8, 0.3, 1.5)
    if events: more(k, c)
    call(init, OBJ, B, CTXE)
    t = 0.0; again = R.choice([-1, -1, 3, 5])
    for s in range(8):
        if s == again:
            put(B + 0x60, [t]); call(reset, OBJ, B, CTXE)
        dt = F(R.choice([0.1, R.uniform(0.001, 0.1)])); prev = t; t = F(t + dt); strength = F(R.choice([1, R.uniform(0.1, 1)]))
        put(B + 0x40, [t] * 4); put(B + 0x50, [t]); put(B + 0x54, [prev]); put(B + 0x64, [dt])
        if events: i32(PARENT + 0x74, k["parent"][s]); i32(B + 0xa0, k["parent"][s] if "event" in k else 0)
        n0 = struct.unpack("<i", u.mem_read(B + 0x74, 4))[0]; u.mem_write(CTXE + 0x40, bytes(16))
        # vf 0x110(this, out mask, collection, strength, context): the strength in xmm3
        set_xmm_f(3, strength); call(emit, OBJ, OUTP, B, 0, (CTXE,))
        n1 = struct.unpack("<i", u.mem_read(B + 0x74, 4))[0]
        k["steps"].append(dict(dt=dt, strength=strength, reset=s == again, times=get(at, n1)[n0:], mask=struct.unpack("<Q", u.mem_read(OUTP, 8))[0],
                               drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0]))
        # some of them die between the steps
        if R.random() < 0.3 and n1 > 4: i32(B + 0x74, n1 // 2); k["steps"][-1]["left"] = n1 // 2
    return k


if __name__ == "__main__":
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    if len(sys.argv) > 3: R.seed(int(sys.argv[3]))
    out = [one(c, True) for _ in range(n) for c in ("Continuous", "Instantaneous", "Instantaneous")] if sys.argv[4:] == ["events"] else [one(c) for _ in range(n) for c in CLS]
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
    print(len(out), "cases,", sum(len(s["times"]) for k in out for s in k["steps"]), "particles, masks", {s["mask"] for k in out for s in k["steps"]})

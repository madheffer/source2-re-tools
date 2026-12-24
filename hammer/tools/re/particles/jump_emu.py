"""Run particles 20261124's emitters' jump (vf 0x130: C_OP_ContinuousEmitter 0x1801058f0, C_OP_InstantaneousEmitter 0x180102f10) in
unicorn, as pre-simulation (0x18001b0b0) and as a start (vf 0x118: 0x180104d90, 0x180102eb0) call it, after emitter_emu.py's run of
steps. Writes what each asked of the collection's frame 0x1800474a0 (time, clock and length, which is replaced by moving the time on)
for emitter-jump.test.ts.

    python jump_emu.py <out.json> [cases per class] [seed]
"""
from emitter_emu import *

FRAME, LOG = 0x1800474a0, []
u.mem_write(FRAME, b"\xc3")
bits = lambda a: struct.unpack("<I", u.mem_read(a, 4))[0]
B = Collection.BASE


def frame(uc, a, s, d):
    dt = xmm_f(1); LOG.append([bits(B + 0x50), bits(B + 0x58), struct.unpack("<I", struct.pack("<f", dt))[0]])
    put(B + 0x50, [F(struct.unpack("<f", u.mem_read(B + 0x50, 4))[0] + dt)])


u.hook_add(UC_HOOK_CODE, frame, begin=FRAME, end=FRAME)


def jumped(cls):
    k = one(cls); j = dict(pre=R.random() < 0.6, step=F(R.choice([0.1, 0.05, R.uniform(0.02, 0.2)])), noDraw=F(R.choice([8, 8, R.uniform(0.1, 2)])), endcap=R.random() < 0.3)
    put(DEF + 0x320, [j["step"]]); put(DEF + 0x340, [j["noDraw"]]); byte(B + 0x8c1, 0x40 if j["endcap"] else 0); LOG.clear()
    if j["pre"]:
        j["to"] = F(R.choice([1, 5, R.uniform(0.05, 9)])); put(B + 0x50, [j["to"]])
        set_xmm_f(1, j["to"]); call({"Continuous": 0x1801058f0, "Instantaneous": 0x180102f10}[cls], OBJ, 0, B, CTXE, (1,))
    else: call({"Continuous": 0x180104d90, "Instantaneous": 0x180102eb0}[cls], OBJ, B, CTXE, 0)
    j.update(frames=[list(x) for x in LOG], drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0]); k["jump"] = j
    return k


if __name__ == "__main__":
    if len(sys.argv) > 3: R.seed(int(sys.argv[3]))
    out = [jumped(c) for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 20) for c in ("Continuous", "Instantaneous")]
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
    js = [k["jump"] for k in out]; print(len(out), "cases,", sum(1 for j in js if j["frames"]), "run again,", sum(1 for j in js if j["frames"] and not j["pre"]), "of them started")

"""gen_transform_vectors.py -- bit-exact vectors for web/src/lib/smartprops/sp-transform.ts from smartprops.dll
20261124 under unicorn: ConcatTransforms 0x180077af0 and the space conversion 0x1800100e0.

python gen_transform_vectors.py <out.json>
"""
import json
import random
import struct
import sys

from sp_emu import Emu

rnd = random.Random(1124)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def rq():
    k = rnd.random()
    if k < 0.1:
        return [0.0, 0.0, 0.0, 0.0]
    q = [rnd.uniform(-1, 1) for _ in range(4)]
    if k < 0.6:
        n = sum(x * x for x in q) ** 0.5
        q = [x / n for x in q]
    return [f32(x) for x in q]


def rv(n, s=100.0):
    return [f32(rnd.uniform(-s, s)) for _ in range(n)]


def main(out):
    e = Emu()
    concat = []
    for _ in range(300):
        a = rv(3) + [f32(rnd.choice([1.0, rnd.uniform(0.1, 3)]))]
        b = rv(3) + [f32(rnd.choice([1.0, rnd.uniform(0.1, 3)]))]
        qa, qb = rq(), rq()
        r = e.call(0x180077af0, xmm={0: a, 1: qa, 2: b, 3: qb})
        concat.append({"a": a, "qa": qa, "b": b, "qb": qb, "p": r.xmm_bits(0), "q": r.xmm_bits(1)})
    conv = []
    for _ in range(300):
        ctx = e.alloc(0x200)
        qe, qo = rq(), rq()
        e.u.mem_write(ctx + 0x110, struct.pack("<4f", *qe))
        e.u.mem_write(ctx + 0x180, struct.pack("<4f", *qo))
        v = rv(3)
        vp = e.alloc(16, struct.pack("<3f", *v))
        outp = e.alloc(16)
        to, frm = rnd.randrange(0, 4), rnd.randrange(0, 4)
        e.call(0x1800100e0, regs={"rcx": ctx, "rdx": outp, "r8": to, "r9": frm}, stack_args=[vp])
        conv.append({"qe": qe, "qo": qo, "v": v, "to": to, "from": frm,
                     "out": list(struct.unpack("<3I", bytes(e.u.mem_read(outp, 12))))})
    json.dump({"concat": concat, "convert": conv}, open(out, "w"))
    print(out, len(concat), len(conv))


if __name__ == "__main__":
    main(sys.argv[1])

"""gen_kv_storage_vectors.py -- KeyValues3 array storage and equality of smartprops.dll 20261124 (0x1800a69d0 case 8)
under unicorn, the reference for web/src/lib/smartprops/kv-storage.test.ts.

    python gen_kv_storage_vectors.py <out.json>

Each case holds two arrays made by the dll's packed setters (generic ones by 0x1800a5370) and runs a list of steps on
them: "eq" 0x1800a69d0(a, b, 0), "f" / "i" GetFloatArray 0x1800a3ec0 / GetIntArray 0x1800a4460 on one of them, "copy"
0x1800a0e80 (b becomes a copy of a). Recorded after each step: the result and both storage bytes (header bits 2..9).
"""
import json
import random
import struct
import sys

from sp_world import World

EQ, FLOATS, INTS, COPY, UNPACK, INIT = 0x1800a69d0, 0x1800a3ec0, 0x1800a4460, 0x1800a0e80, 0x1800a5370, 0x18009e540
# kind: (setter, element format, inline storage, heap storage, element basic type, element subtype)
KINDS = {
    "f32": (0x18009b5d0, "f", 0, 0x48, 5, 0x18), "f64": (0x18009bdf0, "d", 0, 0x58, 5, 0x19),
    "i16": (0x180099da0, "h", 0x98, 0x68, 3, 0x12), "i32": (0x18009a5b0, "i", 0, 0x78, 3, 0x14),
    "u8": (0x1800995b0, "B", 0x88, 0, 4, 0x11), "u32": (0x18009adc0, "I", 0, 0xb8, 4, 0x15),
    "u64": (0x18009c610, "Q", 0, 200, 4, 0x17),
}
FLOATS_IN = [0.0, -0.0, 1.0, 1.5, 1.0 + 2 ** -23, -3.25, float("nan"), float("inf"), float("-inf"), 1e-8, -1e-8, 2e-7, 255.0]
INTS_IN = [0, 1, 2, 7, 200, 255]


def make(w, kind, vals, unpacked):
    setter, fmt, inline, heap, et, es = KINDS[kind]
    kv = w.alloc(0x10)
    w.call(INIT, kv, 1, 8)
    data = w.alloc(max(8, 8 * len(vals)), struct.pack("<%d%s" % (len(vals), fmt), *vals))
    w.call(setter, kv, len(vals), data, 1, inline, heap, 0xb, et, es)
    if unpacked:
        w.call(UNPACK, kv)
    return kv


def main(out):
    w = World()
    w.init()
    rng = random.Random(7)
    storage = lambda kv: (w.q(kv) >> 2) & 0xff  # noqa: E731
    cases = []
    for k in range(400):
        ka = rng.choice(list(KINDS))
        kb = ka if rng.random() < 0.6 else rng.choice(list(KINDS))
        n = rng.choice([0, 1, 2, 3, 3, 4, 5, 8, 9, 31, 32])

        def vals(kind):
            return [rng.choice(FLOATS_IN if kind[0] == "f" else INTS_IN) for _ in range(n)]
        va = vals(ka)
        # mostly the same numbers, sometimes nearly (a sign of zero, a sub-1e-7 step)
        both = (ka[0] == "f") == (kb[0] == "f")
        vb = list(va) if both and rng.random() < 0.85 else vals(kb)
        if ka[0] == "f" and vb and kb[0] == "f" and rng.random() < 0.5:
            j = rng.randrange(n)
            vb[j] = -vb[j] if vb[j] == 0 else vb[j] + rng.choice([0.0, 5e-8])
        ua, ub = rng.random() < 0.15, rng.random() < 0.15
        a, b = make(w, ka, va, ua), make(w, kb, vb, ub)
        steps = []
        start = [storage(a), storage(b)]
        for _ in range(4):
            s = rng.choice(["eq", "eq", "fa", "ia", "copy"])
            r = None
            if s == "eq":
                r = w.call(EQ, a, b, 0) & 0xff
            elif s == "copy":
                w.call(COPY, b, a)
            else:
                m = rng.choice([2, 3, 4])
                buf = w.alloc(0x40)
                x = w.call(FLOATS if s == "fa" else INTS, a, m, buf) & 0xff
                r = [m, x, [w.d(buf + 4 * i) for i in range(m)]]
            steps.append([s, r, storage(a), storage(b)])
        bits = lambda kind, v: [struct.pack("<" + KINDS[kind][1], x).hex() for x in v]  # noqa: E731
        cases.append({"a": [ka, bits(ka, va), ua], "b": [kb, bits(kb, vb), ub], "start": start, "steps": steps})
    w.math.close()
    json.dump(cases, open(out, "w"), separators=(",", ":"))
    print(len(cases), "cases,", sum(1 for c in cases for s in c["steps"] if s[0] == "eq" and s[1]), "equal")


if __name__ == "__main__":
    main(sys.argv[1])

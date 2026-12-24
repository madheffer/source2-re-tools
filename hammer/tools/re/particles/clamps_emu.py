"""The whole numbers a particle function's post-load (vf 0x30) puts into a range, for every class of particles 20261124: each field gets
a row of values, the others keep their defaults, and what stands there afterwards is read. Prints the rows of
web/src/features/particles/cp-usage-clamps.ts; `all` prints instead every other change it sees (a field that follows another one, a
float), which web/src/features/particles/post-load.ts or the function's own code has.

    python clamps_emu.py [all]   (the environment of op2_emu.py)"""
import sys
ALL = len(sys.argv) > 1; sys.argv = [sys.argv[0], "x", "1", "3"]
import inputs_emu as I
from op2_emu import *

INTS, FLOATS, FAR = [*range(-6, 6), 24, 40, 62, 63, 64, 65, 100, 30000], [-1000.0, -2.0, -1.0, -0.5, 0.0, 1e-5, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 10.0, 1000.0], (-6, 30000)

# ranges that hang on another field (post-load.ts, and the constraint's own port)
FOLLOW = {("C_INIT_CreateFromCPs", "m_nMinCP"), ("C_INIT_CreateFromCPs", "m_nMaxCP"), ("C_OP_SetChildControlPoints", "m_nNumControlPoints"),
          ("C_OP_SetControlPointsToParticle", "m_nNumControlPoints"), ("C_OP_WorldTraceConstraint", "m_nCollisionModeMin")}


def run(cls, given):
    """{field: (type, before, after)} with one field given."""
    vt = I.X.vtable(cls); I.free[0] = 0; u.mem_write(OBJ, bytes(max(0x1000, CLASSES[cls]["size"]))); u64(OBJ, vt); top = {}
    for k, v in given.items():
        a, _, b = k.partition("."); top[a] = {b: v} if b else v
    set_fields(cls, OBJ, top); _, numbers = I.place(cls, OBJ, top); i32(DEF + 8, 13); u64(DEF, I.DEFVT)
    old = {n: I.number(a, t) for a, (n, t) in numbers.items()}; call(struct.unpack("<7Q", u.mem_read(vt, 56))[6], OBJ, DEF)
    return {n: (t, old[n], I.number(a, t)) for a, (n, t) in numbers.items()}


for cls in sorted(CLASSES):
    if not cls.startswith(("C_OP_", "C_INIT_")) or not I.X.vtable(cls): continue
    at = struct.unpack("<7Q", u.mem_read(I.X.vtable(cls), 56))[6]
    if at == 0x180018100: continue
    base, rows, rest = run(cls, {}), [], []
    for n, (t, _, _) in base.items():
        got = {v: run(cls, {n: v}) for v in ([True, False] if t == "bool" else FLOATS if t == "float32" else INTS)}
        if t not in ("bool", "float32"):
            lo, hi = (got[v][n][2] for v in FAR); lo, hi = lo if lo != FAR[0] else None, hi if hi != FAR[1] else None
            if (lo is not None or hi is not None) and (cls, n) not in FOLLOW and all(got[v][n][2] == min(max(v, -1e9 if lo is None else lo), 1e9 if hi is None else hi) for v in INTS): rows.append((base[n], n, hi, lo))
        for v, r in got.items():
            rest += [f"{m} {o}>{now}" + (f" by {n} = {v}" if m != n else "") for m, (_, o, now) in r.items() if o != now and not any(m == x[1] for x in rows)]
    if ALL and rest: print(cls, hex(at), *dict.fromkeys(rest), sep="\n    ")
    word = lambda v: "null" if v is None else v
    if not ALL and rows: print(f"  {cls}: [" + ", ".join(f"['{n}', {word(hi)}, {word(lo)}]" for _, n, hi, lo in rows) + f"], // 0x{at:x}")

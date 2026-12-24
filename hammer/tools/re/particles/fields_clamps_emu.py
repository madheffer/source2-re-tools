"""fields_emu.py for control points and components outside their range (the initializers' clamp_cases.py): the other groups' cases
with such values in the fields the post-load puts back (cp-usage-clamps.ts), and InitFromCPSnapshot.

    python fields_clamps_emu.py <out.json> [rounds] [seed] [class,class..]
"""
import json, os, re
import fields_emu as M
from fields_emu import *

ALL = {}
for g in "abcdefghi": __import__(f"fields_{g}_emu"); ALL.update(CASES)
CASES.clear()
import hitbox_world as W

SPARE = HEAP + 0xf0_0000
u64(0x180467980, SPARE); u64(SPARE, SPARE + 0x10); u64(SPARE + 0x10, SPARE + 0x20); hook_import(SPARE + 0x20 + 0x18, lambda uc: None)  # g_pMemAlloc's Free
u64(0x180655a30, SPARE + 0x100); u64(SPARE + 0x100, SPARE + 0x110); hook_import(SPARE + 0x110 + 0xb0, lambda uc: uc.reg_write(UC_X86_REG_RAX, 1))  # no message about a snapshot

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "particles", "cp-usage-clamps.ts"), encoding="utf8").read()
CLAMPS = {m[1]: [(n, int(hi), int(lo)) for n, hi, lo in re.findall(r"\['([\w.]+)', (-?\d+), (-?\d+)\]", m[2])] for m in re.finditer(r"^  C_INIT_(\w+): (\[.*\]),", TABLE, re.M)}
SCHEMA = {c["name"]: c for lib in json.load(open(os.environ.get("SCHEMA") or os.path.join(HERE, "..", "out", "schema_particles.json")))["libs"] for c in lib["classes"]}


def offset(cls, path):
    """Where a field lies in the object."""
    n, _, rest = path.partition("."); todo = [(cls, 0)]
    while todo:
        c, at = todo.pop(); c = SCHEMA[c]
        for f in c["fields"]:
            if f["name"] == n: return at + f["offset"] + (offset(f["type"], rest) if rest else 0)
        todo += [(b["name"], at + b["offset"]) for b in c["bases"]]
    raise KeyError(path)


def points(c):
    """The points no case sets, as a collection makes them: the axes now and a step ago."""
    for i in range(4, 64):
        e = c.CPS + 0xe0 * i; u.mem_write(e, bytes(0xe0)); put(e + 0x18, [1, 0, 0, 0, 0, 1, 0, 1, 0]); put(e + 0x3c, [1, 0, 0, 0, 0, 1, 0, 1, 0]); byte(c.MAP + i, i)
    i32(c.BASE + 0x164, 64)


def walks(f):
    """A path that takes the points behind its start: point 64 is none, the dll reads behind its table there."""
    return f.get("m_bUseRandomCPs") or f.get("m_bCPPairs")


def far(cls, make):
    where = {n: offset("C_INIT_" + cls, n) for n, _, _ in CLAMPS[cls]}
    def f(c, at, w):
        points(c); r = make(c, at, w); fields = r[0]
        for n, hi, lo in CLAMPS[cls]:
            if R.random() < 0.4 or walks(fields) and n != "m_PathParams.m_nStartControlPointNumber": continue
            v = whole(where[n], R.choice([-7, -2] + ([hi + 1, hi + 9] if hi != 64 and not walks(fields) else []))); a, _, b = n.partition(".")
            if b: fields[a][b] = v
            else: fields[n] = v
        return r
    return f


for name, (vt, make, keep, runs) in ALL.items():
    if name in CLAMPS: CASES[name] = (vt, far(name, make), keep, runs)


@case("InitFromCPSnapshot", runs=(1, 2, 3))
def from_snapshot(c, at, w):
    points(c); cp = R.choice([0, 1, 3, -4, 70]); to = R.choice([0, 0, 2, 21, 3, 4, 5, 12]); real = max(0, min(63, cp)); snap = W.snapshot(W.COLS, False); u64(c.CPS + 0xe0 * real + 0x78, W.COLS)
    u64(W.TYPES + 0x10 + 0x120, 0x1800b2400); i32(0x18065a520, *(1 if a in VECS else 2 if a in INTS else 0 for a in range(49)))
    local = R.choice([-1, -1, 0, 2, -5, 66]); angles = flag(0x4fc) if max(-1, min(63, local)) >= 0 or to not in (4, 5, 12) else flag(0x4fc, 0)
    one = lambda o: fix(o, R.choice([1.0, 1.0, 2.0, 5.0, -3.0])) if R.random() < 0.5 else fin(o)
    f = dict(m_nControlPointNumber=whole(0x1e8, cp), m_nAttributeToRead=whole(0x1f8, R.choice([-1, 0, 21] if to in (0, 2, 21) else [3])), m_nAttributeToWrite=whole(0x1fc, to), m_nLocalSpaceCP=whole(0x200, local), m_bRandom=flag(0x204, 0.3),
             m_bReverse=flag(0x205, 0.4), m_nSnapShotIncrement=one(0x208), m_nManualSnapshotIndex=fix(0x380, -1.0) if R.random() < 0.6 else fin(0x380), m_nRandomSeed=whole(0x4f8, R.choice([0, 7])), m_bLocalSpaceAngles=angles)
    return f, sorted({to, 2} if to == 0 else {to}), dict(hit=dict(cp=real, rec=None, may=[True] * 3, snap=snap))


if __name__ == "__main__": M.main()

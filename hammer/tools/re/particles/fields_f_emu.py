"""fields_emu.py for the rare initializers: the points in turn, the root's cached traces, a point's object and its digits."""
from fields_emu import *
from shape_emu import _t0

CACHE = HEAP + 0x90_0000
FAR = F(3.4028234663852886e38)
scale = [1.0]
hook_import(Q + 0x10 + 0xc8, lambda uc: set_xmm_f(0, scale[0]))  # the point's object scale


P.parse_data_directories([1])
SLOTS = {i.name: i.address for e in P.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}


def tier0(name, n):
    fn = getattr(_t0, name); fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float] * n
    hook_import(SLOTS[name.encode()], lambda uc: set_xmm_f(0, fn(*[xmm_f(i) for i in range(n)])))


for name, n in (("V_atan2f", 2), ("V_log10f", 1)): tier0(name, n)


@case("CreateFromCPs", runs=(1, 2, 3))
def from_cps(c, at, w):
    a, b = R.choice([(0, 3), (0, 3), (3, 1), (2, 2), (1, 2)]); before = [r3(200) for _ in range(4)]
    for i, v in enumerate(before): put(c.CPS + 0xe0 * i + 0xc, v)
    return dict(m_nIncrement=whole(0x1e8, R.choice([1, 1, 2, 3])), m_nMinCP=whole(0x1ec, a), m_nMaxCP=whole(0x1f0, b),
                m_nDynamicCPCount=fix(0x1f8, R.choice([-1.0, -1.0, 0.0, 1.0, 2.9, 9.0]))), [0, 1, 2], dict(before=before)


@case("CreateFromPlaneCache", 0x180155ca0)
def from_planes(c, at, w):
    f = dict(m_vecOffsetMin=triple(0x1e8, R.choice([[0.0] * 3, r3(5)])), m_vecOffsetMax=triple(0x1f4, R.choice([[0.0] * 3, r3(9), r3(9)])), m_bUseNormal=flag(0x201))
    on = R.random() < 0.9; n = R.choice([0, 1, 5, 26, 41]); hit, nrm = [r3(500) for _ in range(41)], []
    for i in range(41):
        v = R.choice([[0.0, 0.0, 1.0], [0.0, 0.0, -1.0], r3(1), r3(1)]); q = R.random()
        if q < 0.1: v = [FAR] * 3
        elif q < 0.2: hit[i] = [FAR] * 3
        nrm.append(v)
    u.mem_write(CACHE, bytes(0x21a0)); u64(c.BASE + 0x28, PARENT if on else 0); u64(PARENT + 0x28, 0); u64(PARENT + 0xc8, CACHE); i32(CACHE + 0x2150, n)
    for t, rows in ((0xf60, hit), (0x1710, nrm)):
        for i, v in enumerate(rows):
            for j in range(3): put(CACHE + t + 0x30 * i + 0x10 * j, [v[j]] * 4)
    return f, [0, 1, 2, 21], dict(planes=dict(count=n, hit=sum(hit, []), n=sum(nrm, [])), parentCount=0 if on else None, parentVals={0: []})


@case("RadiusFromCPObject")
def radius(c, at, w):
    scale[0] = R.choice([1.0, uni(0, 4)])
    return dict(m_nControlPoint=whole(0x1e8, R.randint(0, 3))), [3], dict(scale=scale[0])


@case("SequenceFromCP")
def sequence(c, at, w):
    cp = R.randint(0, 3); v = [F(R.choice([0.0, 7.0, 10.0, 305.0, R.randint(0, 99999), R.uniform(0, 5000), -4.0, 0.5])) for _ in range(3)]
    w["cps"][cp][0] = v; put(c.CPS + 0xe0 * cp, v)
    return dict(m_bKillUnused=flag(0x1e8), m_bRadiusScale=flag(0x1e9), m_nCP=whole(0x1ec, cp), m_vecOffset=triple(0x1f0, R.choice([[0.0] * 3, r3(9), [0.0, 4.0, 0.0]]))), [0, 1, 2, 9]


if __name__ == "__main__": main()

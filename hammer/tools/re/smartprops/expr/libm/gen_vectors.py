"""Test vectors for web/src/lib/smartprops/expr/libm (the float math behind the expression library's built-ins).

tier0_20261124.dll is loaded natively (Windows, ctypes) and each V_* export is called through a small stub that moves
raw float bits into xmm0 / xmm1 and back, so NaN payloads and signalling NaNs reach the function untouched. The libm
entries test the CPU-dispatch flag 0x1803ab28c and take their FMA3 path when it is set; the script asserts the flag
is 1 (FMA + AVX + OSXSAVE on this CPU), which is the path the TS ports follow. Unicorn cannot run these: its QEMU 5
core rejects every VEX instruction (vfmadd231ss → UC_ERR_INSN_INVALID), so the native call is the reference.

smartprops_20261124.dll floorf / ceilf / sqrtf are SSE-only and run in unicorn (image mapped at its base).

    python tools/re/smartprops/expr/libm/gen_vectors.py        (writes web/src/lib/smartprops/expr/libm/*.vectors.json)
"""
import ctypes, json, math, os, random, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(ROOT, "tools", "re", "binaries")
if not os.path.exists(os.path.join(BIN, "tier0_20261124.dll")):  # a worktree has no binaries: use the main checkout's
    BIN = os.path.join(ROOT, "..", "..", "..", "tools", "re", "binaries")
OUT = os.path.join(ROOT, "web", "src", "lib", "smartprops", "expr", "libm")
IMAGE = 0x180000000

F = lambda b: struct.unpack("<f", struct.pack("<I", b & 0xffffffff))[0]
B = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]


# ---- native tier0 -------------------------------------------------------------------------------------------------
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.LoadLibraryExW.restype = ctypes.c_void_p
k32.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
k32.VirtualAlloc.restype = ctypes.c_void_p
k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
tier0 = k32.LoadLibraryExW(os.path.abspath(os.path.join(BIN, "tier0_20261124.dll")), None, 0)
assert tier0, ctypes.get_last_error()
rel = lambda a: tier0 + (a - IMAGE)
assert ctypes.c_int32.from_address(rel(0x1803ab28c)).value == 1, "CPU-dispatch flag 0x1803ab28c is 0: no FMA3 path"
stubs = k32.VirtualAlloc(None, 0x1000, 0x3000, 0x40)
_n = [0]
_keep = []


def native(addr):
    """uint32 f(uint32 xbits, uint32 ybits): movd xmm0, ecx; movd xmm1, edx; call; movd eax, xmm0."""
    code = (bytes.fromhex("4883ec28" "660f6ec1" "660f6eca" "48b8") + struct.pack("<Q", rel(addr))
            + bytes.fromhex("ffd0" "660f7ec0" "4883c428" "c3"))
    at = stubs + 64 * _n[0]; _n[0] += 1
    ctypes.memmove(at, code, len(code))
    fn = ctypes.CFUNCTYPE(ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32)(at)
    _keep.append(fn)
    return fn


# ---- inputs -------------------------------------------------------------------------------------------------------
rng = random.Random(20261124)
SPECIAL = [0, 0x80000000, 0x7f800000, 0xff800000, 0x7fc00000, 0xffc00000, 0x7f800001, 0xffa00001, 0x7fc12345,
           1, 0x80000001, 0x007fffff, 0x807fffff, 0x00400000, 0x00800000, 0x80800000, 0x7f7fffff, 0xff7fffff,
           0x3f800000, 0xbf800000, 0x3f000000, 0xbf000000, 0x40000000, 0x3f7fffff, 0x3f800001, 0x33800000, 0x34000000]


def around(x, k=3):
    b = B(x)
    return [(b + d) & 0xffffffff for d in range(-k, k + 1)]


def floats(lo, hi, n):
    return [B(rng.uniform(lo, hi)) for _ in range(n)]


def logspace(lo_e, hi_e, n, neg=True):
    out = []
    for _ in range(n):
        v = 2.0 ** rng.uniform(lo_e, hi_e)
        out.append(B(-v if neg and rng.random() < 0.5 else v))
    return out


def unary(rng_lo, rng_hi, thresholds=(), n_rand=1000, n_range=1600, extra=()):
    xs = list(SPECIAL) + [rng.getrandbits(32) for _ in range(n_rand)] + floats(rng_lo, rng_hi, n_range)
    xs += logspace(-40, 8, 300) + list(extra)
    for t in thresholds:
        xs += around(t) + around(-t)
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x); out.append(x)
    return out


def binary(pairs):
    seen, out = set(), []
    for p in pairs:
        if p not in seen:
            seen.add(p); out.append(p)
    return out


def run1(fn, xs):
    return [(x, fn(x, 0)) for x in xs]


def run2(fn, ps):
    return [(x, y, fn(x, y)) for x, y in ps]


def pack(rows):
    return "".join("%08x" % v for r in rows for v in r)


def write(name, entries):
    path = os.path.join(OUT, name)
    with open(path, "w", newline="\n") as fh:
        json.dump(entries, fh, indent=0)
        fh.write("\n")
    print(path, {k: len(v["v"]) // (8 * (v["args"] + 1)) for k, v in entries.items()})


def entry(addr, rows, args=1):
    return {"addr": "0x%x" % addr, "args": args, "v": pack(rows)}


halves = [B(k / 2) for k in range(-40, 41)] + [B(k + d) for k in range(-6, 7) for d in (0.49999997, -0.49999997)]

# ---- tier0 functions ------------------------------------------------------------------------------------------------
TIER0 = {
    # new ports
    "atanf": (0x180007ef0, unary(-30, 30, (0.4375, 0.6875, 1.1875, 2.4375, 5.5e18, 2.0 ** 62))),
    "sinhf": (0x1800082a0, unary(-95, 95, (2.0 ** -14, 36.12, 89.41598629223294, 88.7, 1.0))),
    "coshf": (0x180007f70, unary(-95, 95, (2.0 ** -14, 36.12, 89.41598629223294, 88.7, 1.0))),
    "tanhf": (0x180008320, unary(-12, 12, (2.0 ** -13, 10.0, 1.0, 0.9, 0.5))),
    "expf": (0x180007f90, unary(-110, 95, (88.72283935546875, 88.7228, -103.972, -103.27892990343184, -87.3365))),
    "exp2f": (0x180007fb0, unary(-160, 140, (2.0 ** 31, 128.0, -126.0, -149.0, -150.0, 0.5, 229 / math.log(2)),
                                 extra=halves + floats(-3, 3, 400))),
    "log2f": (0x180008130, unary(0, 4, (0.7071067811865476, 1.0, 0.5, 2.0), extra=floats(0.9, 1.1, 400))),
    "log10f": (0x180008160, unary(0, 4, (0.9375, 1.0625, 1.0, 0.5, 2.0), extra=floats(0.9, 1.1, 400))),
    # existing ports (mesh-import / uv-unwrap / mesh), checked against 20261124
    "sinf": (0x180008280, unary(-10, 10, (0.7853981633974483, 16779436.0, 3373259520.0), extra=logspace(-20, 40, 300))),
    "cosf": (0x180007f50, unary(-10, 10, (0.7853981633974483, 16779436.0, 3373259520.0), extra=logspace(-20, 40, 300))),
    "tanf": (0x180008300, unary(-10, 10, (0.7853981633974483, 2.0 ** -13, 2.0 ** -27, 3373259264.0),
                                extra=logspace(-20, 40, 300))),
    "asinf": (0x180007ec0, unary(-1.2, 1.2, (0.5, 1.0))),
    "acosf": (0x180007e80, unary(-1.2, 1.2, (0.5, 1.0))),
    "logf": (0x180008110, unary(0, 4, (0.9375, 1.0625, 1.0), extra=floats(0.9, 1.1, 400))),
    "roundf": (0x1800081c0, unary(-10, 10, (2.0 ** 23, 2.0 ** 22), extra=halves)),
}


def pairs_fmodf():
    ps = [(a, b) for a in SPECIAL[:20] for b in SPECIAL[:20]]
    ps += [(rng.getrandbits(32), rng.getrandbits(32)) for _ in range(1200)]
    for _ in range(1500):
        x = rng.uniform(-1, 1) * 2.0 ** rng.uniform(-30, 60)
        y = rng.uniform(-1, 1) * 2.0 ** rng.uniform(-30, 30)
        ps.append((B(x), B(y)))
    for _ in range(300):
        y = rng.uniform(-10, 10); k = rng.randint(-20, 20)
        ps += [(B(F(B(y)) * k), B(y)), (B(y), B(y)), (B(-y), B(y))]
    return binary(ps)


def pairs_powf():
    ps = [(a, b) for a in SPECIAL[:20] for b in SPECIAL[:20]]
    ps += [(rng.getrandbits(32), rng.getrandbits(32)) for _ in range(800)]
    for _ in range(1200):
        ps.append((B(rng.uniform(0, 10)), B(rng.uniform(-20, 20))))
    for _ in range(300):
        ps.append((B(rng.uniform(0.9, 1.1)), B(rng.uniform(-1000, 1000))))
        ps.append((B(-rng.uniform(0, 10)), B(float(rng.randint(-20, 20)))))
    return binary(ps)


def rounded(fn):
    """The double function rounded once to float (None where it raises): the reference that finds the hard cases."""
    def r(xb):
        try:
            return B(fn(F(xb)))
        except (ValueError, OverflowError, ZeroDivisionError):
            return None
    return r


REF = {"atanf": math.atan, "sinhf": math.sinh, "coshf": math.cosh, "tanhf": math.tanh, "expf": math.exp,
       "exp2f": lambda x: 2.0 ** x, "log2f": math.log2, "log10f": math.log10, "sinf": math.sin, "cosf": math.cos,
       "tanf": math.tan, "asinf": math.asin, "acosf": math.acos, "logf": math.log}
HARD_RANGE = {"atanf": (-30, 30), "sinhf": (-90, 90), "coshf": (-90, 90), "tanhf": (-10, 10), "expf": (-104, 89),
              "exp2f": (-150, 128), "log2f": (0, 4), "log10f": (0, 4), "sinf": (-10, 10), "cosf": (-10, 10),
              "tanf": (-10, 10), "asinf": (-1, 1), "acosf": (-1, 1), "logf": (0, 4)}


def hard(name, fn, n=400000, keep=600):
    """Inputs where the export differs from the correctly rounded double result: the rows that tell ports apart."""
    ref, (lo, hi) = rounded(REF[name]), HARD_RANGE[name]
    found = []
    for i in range(n):
        x = B(rng.uniform(lo, hi)) if i % 4 else rng.getrandbits(32)
        want = ref(x)
        if want is not None and fn(x, 0) != want and (want & 0x7fffffff) <= 0x7f800000:
            found.append(x)
            if len(found) >= keep:
                break
    return found


def main():
    out = {}
    for name, (addr, xs) in TIER0.items():
        fn = native(addr)
        if name in REF:
            xs = xs + [x for x in hard(name, fn) if x not in set(xs)]
        out[name] = entry(addr, run1(fn, xs))
    out["fmodf"] = entry(0x180008010, run2(native(0x180008010), pairs_fmodf()), 2)
    out["powf"] = entry(0x1800081a0, run2(native(0x1800081a0), pairs_powf()), 2)
    groups = {
        "crt-atanf.vectors.json": ["atanf"],
        "crt-hyperbolic.vectors.json": ["sinhf", "coshf", "tanhf"],
        "crt-expf.vectors.json": ["expf", "exp2f"],
        "crt-logs.vectors.json": ["log2f", "log10f"],
        "crt-fmodf.vectors.json": ["fmodf"],
        "existing-crt.vectors.json": ["sinf", "cosf", "tanf", "asinf", "acosf", "logf", "powf", "roundf"],
    }
    for file, names in groups.items():
        write(file, {n: out[n] for n in names})
    sys.path.insert(0, HERE)
    from smartprops_emu import smartprops_vectors
    write("smartprops-crt.vectors.json", smartprops_vectors(BIN, unary))


if __name__ == "__main__":
    main()

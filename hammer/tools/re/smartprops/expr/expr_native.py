"""Run smartprops_20261124.dll's generic expression library natively (Windows, ctypes) and write test vectors.

smartprops_20261124.dll and tier0_20261124.dll are copied into a scratch folder as smartprops.dll / tier0.dll (the
import names) and loaded with LoadLibraryEx; the library's internal functions are called at their image offsets.
Unicorn is not used: the built-ins reach tier0's libm FMA3 paths, which unicorn's x86 core cannot run.

Per case the script registers the same symbols the TS test registers (corpus variables as float, a few typed and
vector variables, stand-in smart-prop functions), compiles with the dll's compile entry 0x18007b520 (what the smart
prop wrapper 0x180015aa0 calls, string literals off), and evaluates with the VM 0x18007e360.

    python expr_native.py <cases.json> <out.vectors.json>
cases.json: {"exprs": [...]} (gen_cases.py writes it)
"""
import ctypes, json, os, re, shutil, struct, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries"
IMAGE = 0x180000000

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.LoadLibraryExW.restype = ctypes.c_void_p
k32.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
k32.GetProcAddress.restype = ctypes.c_void_p
k32.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]

TMP = os.path.join(tempfile.gettempdir(), "sp_expr_native")
os.makedirs(TMP, exist_ok=True)
for src, dst in (("tier0_20261124.dll", "tier0.dll"), ("smartprops_20261124.dll", "smartprops.dll")):
    if not os.path.exists(os.path.join(TMP, dst)):
        shutil.copy(os.path.join(BIN, src), os.path.join(TMP, dst))
T0 = k32.LoadLibraryExW(os.path.join(TMP, "tier0.dll"), None, 8)
SP = k32.LoadLibraryExW(os.path.join(TMP, "smartprops.dll"), None, 8)
assert T0 and SP, ctypes.get_last_error()
A = lambda a: SP + (a - IMAGE)
P, I, U = ctypes.c_void_p, ctypes.c_int64, ctypes.c_uint64


def fn(addr, res, *args):
    return ctypes.CFUNCTYPE(res, *args)(A(addr))


sym_init = fn(0x180078ae0, None, P)                       # registers true/false/pi and the built-ins
reg_const = fn(0x1800786f0, P, P, P, P, ctypes.c_uint32)
reg_var = fn(0x1800793c0, P, P, P, P, U, U, U)
reg_func = fn(0x180078de0, P, P, P, P, U, U, P)
compile_ = fn(0x18007b520, ctypes.c_uint8, P, ctypes.c_char_p, P, P, P)
ev_ctor = fn(0x18007dd40, P, P, P)
evaluate = fn(0x18007e360, ctypes.c_uint8, P, P, P, P)
buf_ctor = ctypes.CFUNCTYPE(None, P, ctypes.c_int, ctypes.c_int, ctypes.c_int)(
    k32.GetProcAddress(T0, b"??0CUtlBuffer@@QEAA@HHW4BufferFlags_t@0@@Z"))

KEEP = []
f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
bits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
FN = ctypes.CFUNCTYPE(ctypes.c_float, P, ctypes.POINTER(ctypes.c_float), ctypes.c_int)


def cbs():
    b = ctypes.create_string_buffer(16)
    struct.pack_into("<iIQ", b, 0, 0, 0xc0000008, 0)
    return b


def cbs_text(b):
    n, flags, ptr = struct.unpack_from("<iIQ", b, 0)
    n &= 0x3fffffff
    if not n:
        return ""
    raw = bytes(b[8:8 + n]) if flags >> 30 & 1 else ctypes.string_at(ptr, n)
    return raw.decode("latin1")  # byte string, as the TS port keeps it


def result_errors(out):
    """The register result {CUtlVector<CBufferString> errors; ...}: count +0, data +8, value at +0x18."""
    n, = struct.unpack_from("<i", out, 0)
    data, = struct.unpack_from("<Q", out, 8)
    errs = []
    for k in range(n):
        e = (ctypes.c_char * 16).from_address(data + 16 * k)
        errs.append(cbs_text(e))
    return errs


# --- stand-in functions (the TS test defines the same ones) --------------------------------------------------------
def stand_ins():
    """name, nparams, foldable, python body over float32 args."""
    return [
        ("InstanceCount", 0, 0, lambda a: 4.0),
        ("InstanceIndex", 0, 0, lambda a: 2.0),
        ("EvaluationDepth", 0, 0, lambda a: 1.0),
        ("MaxEvaluationDepth", 0, 0, lambda a: 8.0),
        ("PathParameter", 0, 0, lambda a: 0.375),
        ("LinearScale", 0, 0, lambda a: 96.0),
        ("LineLength", 0, 0, lambda a: 300.5),
        ("RandomFloat", 2, 0, lambda a: f32(a[0] + f32(f32(a[1] - a[0]) * 0.25))),
        ("RandomInt", 2, 0, lambda a: f32(a[1])),
        ("UScale", 0, 0, lambda a: 1.5),
        ("VScale", 0, 0, lambda a: 0.75),
        ("TestFold2", 2, 1, lambda a: f32(f32(a[0] * 10.0) + a[1])),
        ("TestArgs3", 3, 0, lambda a: f32(f32(f32(a[0] * 100.0) + f32(a[1] * 10.0)) + a[2])),
    ]


# typed and vector variables (name, type, comps, raw little-endian bytes of the value)
TYPED = [
    ("bVar", 1, 1, b"\x01"), ("bOff", 1, 1, b"\x00"), ("i8", 2, 1, struct.pack("<b", -7)),
    ("i16", 3, 1, struct.pack("<h", -1234)), ("i32", 4, 1, struct.pack("<i", 100000)),
    ("u8", 5, 1, struct.pack("<B", 200)), ("u16", 6, 1, struct.pack("<H", 60000)),
    ("u32", 7, 1, struct.pack("<I", 3000000000)),
    ("v2", 8, 2, struct.pack("<2f", 1.25, -2.5)), ("v3", 8, 3, struct.pack("<3f", 3.0, 4.0, 12.0)),
    ("c4", 8, 4, struct.pack("<4f", 0.25, 0.5, 0.75, 1.0)),
]


def var_value(name):
    """Deterministic float for a corpus variable: 0..63 in steps of 0.5, from the name's bytes."""
    h = 0
    for c in name.encode():
        h = (h * 31 + c) & 0xffff
    return (h % 128) * 0.5


class Ctx:
    def __init__(self, var_names):
        self.sym = ctypes.create_string_buffer(0xb0)
        for o in (0x60, 0x80, 0xa0):
            struct.pack_into("<i", self.sym, o, 0x20)
        sym_init(self.sym)
        self.reg_errors = []
        self.values = {}
        for name, n, fold, body in stand_ins():
            def cb(ev, args, count, body=body, n=n):
                return body([args[k] for k in range(n)])
            c = FN(cb)
            KEEP.append(c)
            out = ctypes.create_string_buffer(0x20)
            nm = ctypes.c_char_p(name.encode())
            reg_func(self.sym, out, ctypes.addressof(nm), n, fold, ctypes.cast(c, P))
            self.reg_errors += result_errors(out)
        for name, t, comps, raw in [(v, 8, 1, struct.pack("<f", var_value(v))) for v in var_names] + TYPED:
            out = ctypes.create_string_buffer(0x20)
            nm = ctypes.c_char_p(name.encode())
            reg_var(self.sym, out, ctypes.addressof(nm), t, comps, 1)
            errs = result_errors(out)
            self.reg_errors += errs
            idx, = struct.unpack_from("<H", out, 0x18)
            if not errs:
                store = ctypes.create_string_buffer(raw, 16)
                KEEP.append(store)
                self.values[idx] = store
        self.ev = ctypes.create_string_buffer(0x40)
        ev_ctor(self.ev, self.sym)
        n, = struct.unpack_from("<i", self.ev, 0x18)
        arr, = struct.unpack_from("<Q", self.ev, 0x20)
        for idx, store in self.values.items():
            assert idx < n
            ctypes.c_uint64.from_address(arr + 8 * idx).value = ctypes.addressof(store)

    def run(self, expr):
        comp = ctypes.create_string_buffer(0x100)
        for o in (0x18, 0x38, 0x58, 0x78):
            struct.pack_into("<i", comp, o, 0x20)
        buf_ctor(ctypes.addressof(comp) + 0x88, 0, 0, 0)
        prog = ctypes.create_string_buffer(0x58)
        err = cbs()
        ok = compile_(comp, expr.encode("utf-8"), self.sym, prog, err)
        r = {"e": expr, "ok": bool(ok), "err": cbs_text(err)}
        # (op 0x14 operands end with an uninitialised byte: the TS test masks it)
        if ok:
            n, = struct.unpack_from("<i", prog, 0)
            p, = struct.unpack_from("<Q", prog, 8)
            r["code"] = ctypes.string_at(p, n).hex() if n else ""
            nv, = struct.unpack_from("<i", prog, 0x18); pv, = struct.unpack_from("<Q", prog, 0x20)
            nf, = struct.unpack_from("<i", prog, 0x30); pf, = struct.unpack_from("<Q", prog, 0x38)
            r["vars"] = list(struct.unpack("<%dH" % nv, ctypes.string_at(pv, 2 * nv))) if nv else []
            r["funcs"] = list(struct.unpack("<%dH" % nf, ctypes.string_at(pf, 2 * nf))) if nf else []
            r["temps"], = struct.unpack_from("<i", prog, 0x48)
            val = ctypes.c_float(0)
            e2 = cbs()
            r["evalOk"] = bool(evaluate(self.ev, prog, ctypes.byref(val), e2))
            r["value"], = struct.unpack("<I", bytes(val))  # raw bits (NaN payloads kept)
            r["evalErr"] = cbs_text(e2)
        return r


def main():
    cases = json.load(open(sys.argv[1], encoding="utf-8"))
    ctx = Ctx(cases["vars"])
    res = [ctx.run(e) for e in cases["exprs"]]
    json.dump({"vars": cases["vars"], "regErrors": ctx.reg_errors, "cases": res},
              open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(len(res), "cases,", sum(r["ok"] for r in res), "compiled", "reg errors:", ctx.reg_errors)


if __name__ == "__main__":
    main()

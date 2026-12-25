"""hammer.dll 20261112's own v37 -> v38 vmap step (the element visitor 0x18064a100: light_omni -> light_omni2, light_spot and
light_ortho -> light_barn) in unicorn on one element. The DmElement calls (FindAttribute 0x1805c74d0, AddAttribute
0x1805c70f0, the typed SetValues, RemoveAttribute 0x1805c93f0) act on a dict of attributes the way their decompile does: a
SetValue on an attribute of another type changes nothing. Symbols are tier0's (an empty string is the null symbol). The
number parsers and printers are tier0_20261112's, called natively.
The expected values of web/src/lib/vmap/upgrade-legacy-lights.vectors.json.

python tools/re/lights/legacy_upgrade_emu.py [cases per class] [out.json]
"""
import os, sys, json, struct, random, ctypes
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..").replace("\\", "/")
sys.path.insert(0, R + "/lights"); sys.path.insert(0, R + "/rnquery")
import capstone
import rn_emu
from hammer_emu import HammerEmu, fbits, bitsf, f32
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *

RCX, RDX, R8, R9, RAX, X0, X1 = UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_XMM0, UC_X86_REG_XMM1
t0 = ctypes.WinDLL(os.path.abspath(os.path.join(rn_emu.BIN, "tier0_20261112.dll")))
P, F, I = ctypes.c_void_p, ctypes.c_float, ctypes.c_int
def nat(name, res, *args):
    f = getattr(t0, name); f.restype, f.argtypes = res, list(args); return f
s2f = nat("V_StringToFloat32", F, ctypes.c_char_p, F, P, P, ctypes.c_uint, P)
s2i = nat("V_StringToInt32", I, ctypes.c_char_p, I, P, P, ctypes.c_uint, P)
f2s = nat("V_FloatToString_Unsafe", None, F, ctypes.c_char_p)
i2s = nat("V_Int32ToString_Unsafe", None, I, ctypes.c_char_p)
lg = nat("V_log2f", F, F)

def _he(self):  # only the mathlib code this step runs, not the whole .text
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.skipdata = True; md.detail = True
    for lo, hi in ((0x18064a100, 0x18064c300), (0x180bf0000, 0x180c10000)):
        for i in md.disasm(bytes(self.img[lo - self.base:hi - self.base]), lo):
            if i.mnemonic == "dpps": self.u.hook_add(UC_HOOK_CODE, self._dpps, begin=i.address, end=i.address, user_data=i)
            if i.mnemonic in ("rsqrtps", "rsqrtss", "rcpps", "rcpss"):
                self.u.hook_add(UC_HOOK_CODE, self._estimate, begin=i.address, end=i.address, user_data=(i.mnemonic, i.op_str, i.size))
rn_emu.Emu._hook_estimates = _he

rd = lambda uc, r: uc.reg_read(r)
xf = lambda uc, r: bitsf(uc.reg_read(r) & 0xffffffff)
def cstr(p):
    if not p: return None
    b = b""
    while True:
        c = bytes(u.mem_read(p, 1))
        if c == b"\0": return b
        b += c; p += 1
def h(fn):
    def g(uc):
        r = fn(uc)
        if isinstance(r, float): uc.reg_write(X0, fbits(r))
        elif r is not None: uc.reg_write(RAX, r & 0xffffffffffffffff)
        e._ret(uc)
    return g
def tostr(fn, conv):
    def g(uc):
        b = ctypes.create_string_buffer(64); fn(conv(uc), b); u.mem_write(rd(uc, RDX), b.value + b"\0")
    return g
def scan(uc):  # "%d %d %d %d"
    sp = rd(uc, UC_X86_REG_RSP); at = [rd(uc, R8), rd(uc, R9)] + list(struct.unpack("<QQ", bytes(u.mem_read(sp + 0x28, 16))))
    s, i, n = cstr(rd(uc, RCX)).decode(), 0, 0
    import re
    for p in at:
        m = re.compile(r"\s*([+-]?\d+)").match(s, i)
        if not m: break
        u.mem_write(p, struct.pack("<I", int(m.group(1)) & 0xffffffff)); i = m.end(); n += 1
    return n
ext = {b"V_log2f": h(lambda uc: float(lg(xf(uc, X0)))),
       b"V_stricmp_fast": h(lambda uc: 0 if (cstr(rd(uc, RCX)) or b"").lower() == (cstr(rd(uc, RDX)) or b"").lower() else 1),
       b"V_StringToFloat32": h(lambda uc: float(s2f(cstr(rd(uc, RCX)), xf(uc, X1), None, None, 0, None))),
       b"V_StringToInt32": h(lambda uc: s2i(cstr(rd(uc, RCX)), struct.unpack("<i", struct.pack("<I", rd(uc, RDX) & 0xffffffff))[0], None, None, 0, None) & 0xffffffff),
       b"V_FloatToString_Unsafe": h(tostr(f2s, lambda uc: xf(uc, X0))),
       b"V_Int32ToString_Unsafe": h(tostr(i2s, lambda uc: struct.unpack("<i", struct.pack("<I", rd(uc, RCX) & 0xffffffff))[0])),
       b"V_sscanf": h(scan)}
e = HammerEmu(extra=ext); u = e.u
def hook(a, fn): g = h(fn); u.hook_add(UC_HOOK_CODE, lambda uc, ad, s, d: g(uc), begin=a, end=a)
syms, names = {}, {}
def sym(b):
    if not b: return 0
    if b not in syms: syms[b] = e.put(b + b"\0"); names[syms[b]] = b
    return syms[b]
NODE, EP = 0x1111000, 0x2222000
attrs = {}  # element -> {name: [pointer, type, value pointer]}, in creation order
STR, FLT, V3, QA = 5, 3, 10, 12
def add(el, name, ty, data):
    v = e.put(data.ljust(16, b"\0")); p = e.put(b"\0" * 0x40)
    u.mem_write(p + 8, struct.pack("<Q", v)); u.mem_write(p + 0x1c, struct.pack("<I", ty)); u.mem_write(p + 0x20, struct.pack("<Q", sym(name)))
    attrs[el][name] = [p, ty, v]; return p
symat = lambda p: names[struct.unpack("<Q", bytes(u.mem_read(p, 8)))[0]]
def of(p): return next(a for d in attrs.values() for a in d.values() if a[0] == p)
def setv(types, n):
    def g(uc):
        a = of(rd(uc, RCX))
        if a[1] in types: u.mem_write(a[2], bytes(u.mem_read(rd(uc, RDX), n)))
    return g
def makesym(uc): u.mem_write(rd(uc, RDX), struct.pack("<Q", sym(cstr(rd(uc, R8))))); return rd(uc, RDX)
def fmt(uc):  # 0x180099730(CBufferString, format, ...): the result's text pointer at +8
    f = cstr(rd(uc, RDX)).decode(); sp = rd(uc, UC_X86_REG_RSP)
    a = struct.unpack("<QQQ", struct.pack("<QQ", rd(uc, R8), rd(uc, R9)) + bytes(u.mem_read(sp + 0x28, 8)))
    if "f" in f: v = tuple(struct.unpack("<d", struct.pack("<Q", x))[0] for x in a); s = " ".join(crtf(x) for x in v)
    else: s = "%d %d %d" % tuple(x & 0xffffffff for x in a)
    u.mem_write(rd(uc, RCX), struct.pack("<IIQ", len(s), len(s), e.put(s.encode() + b"\0"))); return rd(uc, RCX)
def crtf(x):  # tier0's own "%f" (its CRT rounds a tie away from zero, Python's to even)
    b = ctypes.create_string_buffer(400); t0.V_snprintf(b, 400, b"%f", ctypes.c_double(x)); return b.value.decode()
hook(0x1805c74d0, lambda uc: attrs[rd(uc, RCX)].get(symat(rd(uc, RDX)), [0])[0])
hook(0x1805c70f0, lambda uc: add(rd(uc, RCX), symat(rd(uc, RDX)), rd(uc, R8) & 0xff, b""))
hook(0x18062cbe0, lambda uc: EP)
hook(0x1805cf380, setv((STR,), 8)); hook(0x1805ce9d0, setv((FLT,), 4)); hook(0x1805ced90, setv((V3,), 12)); hook(0x1805cf900, setv((QA,), 12))
hook(0x1805c93f0, lambda uc: (attrs[rd(uc, RCX)].pop(cstr(rd(uc, RDX)), None), None)[1])
hook(0x180099730, fmt)
hook(0x1805db940, lambda uc: e.put(b"?\0"))
hook(0x1815b9a78, lambda uc: None)
vt = e.put(b"\0" * 0x400); u.mem_write(vt + 0x1a8, struct.pack("<Q", e._stub(h(makesym)))); dm = e.put(struct.pack("<Q", vt))
nop = lambda uc: None
for d in e.pe.DIRECTORY_ENTRY_IMPORT:  # CBufferString::Purge, Msg
    for i in d.imports:
        if i.name and (b"Purge" in i.name or i.name == b"Msg"): u.mem_write(i.address, struct.pack("<Q", e._stub(h(nop))))
IMG = bytes(u.mem_read(e.base, len(e.img)))
TLS = 0x7fe00000; u.mem_map(TLS, 0x10000)
u.reg_write(UC_X86_REG_GS_BASE, TLS); u.mem_write(TLS + 0x58, struct.pack("<Q", TLS + 0x1000)); u.mem_write(TLS + 0x1000, struct.pack("<Q", TLS + 0x2000) * 64)
u.mem_write(TLS + 0x2228, struct.pack("<i", 0x7fffffff))  # the function statics count as made (they are all zero)
BRK = e.brk

def run(cls, keys, origin, angles):
    u.mem_write(e.base, IMG); u.mem_write(0x1821b6968, struct.pack("<Q", dm)); e.brk = BRK; syms.clear(); names.clear()
    attrs.clear(); attrs.update({NODE: {}, EP: {}})
    add(NODE, b"origin", V3, struct.pack("<3f", *origin)); add(NODE, b"angles", QA, struct.pack("<3f", *angles))
    for k, v in {"classname": cls, **keys}.items(): add(EP, k.encode(), STR, struct.pack("<Q", sym(v.encode())))
    e.call(0x18064a100, (NODE,))
    def val(a):
        if a[1] == STR: return names.get(struct.unpack("<Q", bytes(u.mem_read(a[2], 8)))[0], b"").decode()
        return num(struct.unpack("<f", bytes(u.mem_read(a[2], 4)))[0])
    v3 = lambda n: [num(x) for x in struct.unpack("<3f", bytes(u.mem_read(attrs[NODE][n][2], 12)))]
    return {"origin": v3(b"origin"), "angles": v3(b"angles"), "keys": [[k.decode(), val(a)] for k, a in attrs[EP].items()]}
def num(v): return "nan" if v != v else "inf" if v == float("inf") else "-inf" if v == float("-inf") else v

if __name__ == "__main__":
    from legacy_cases import case
    r = random.Random(38); Z = [0.0, 0.0, 0.0]; O = [8.0, 16.0, 24.0]; W = {"color": "255 255 255"}
    fix = [(c, {}, Z, Z) for c in ("light_spot", "light_omni", "light_ortho")] + [
        ("light_spot", {"brightness": "0", **W}, O, [90.0, 0.0, 0.0]), ("light_ortho", {"ortholightwidth": "0", **W}, O, Z),
        ("light_spot", {"outerconeangle": "0", **W}, O, Z), ("light_spot", {"outerconeangle": "90", **W}, O, Z), ("light_spot", {"range": "1", **W}, O, Z),
        ("light_spot", {"range": "0", **W}, O, Z), ("light_omni", {"range": "-5", "color": "", "brightness": "x"}, O, Z), ("light_omni", {"color": "300 -1 12 7", "directlight": "1", "baked_light_indexing": "2"}, O, Z),
        ("LIGHT_SPOT", {"attenuation0": "0.0005", "attenuation1": "1", "attenuation2": "0"}, O, Z), ("light_spot", {"attenuation0": "1", "attenuation1": "0.0005", "attenuation2": "0.0005"}, O, Z),
        ("light_barn", {"range": "7"}, O, Z)]
    cs = fix + [case(r, c) for c in ["light_spot", "light_ortho", "light_omni"] * (int(sys.argv[1]) if len(sys.argv) > 1 else 14)]
    out = [{"cls": c, "keys": k, "origin": o, "angles": a, "out": run(c, k, o, a)} for c, k, o, a in cs]
    open(sys.argv[2] if len(sys.argv) > 2 else "upgrade.json", "w").write("[\n" + ",\n".join(json.dumps(x) for x in out) + "\n]\n")

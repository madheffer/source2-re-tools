"""Named values between types: particles_20261124.dll's conversion 0x180382f20 with the table 0x180399e20 and its converters, for
web/src/features/particle-sim/named-store.test.ts. Each case sets a value of a type C_OP_SetVariable writes on an entry of every type,
then reads the entry as the types the inputs ask for (values as bits). Texts go through tier0_20261124.dll's own V_vsnprintf, V_StripExcessTrailingZeros
and V_atofloat32, run in a second emulator.

    python named_convert_emu.py <out.json> [seed]      (HAMMER_BINARIES as for op2_emu.py)"""
import json, random, sys
from emu_base import *

R = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
u64 = lambda at, *v: u.mem_write(at, struct.pack("<%dQ" % len(v), *v)); rd = lambda at: struct.unpack("<Q", u.mem_read(at, 8))[0]; d32 = lambda at: struct.unpack("<I", u.mem_read(at, 4))[0]
reg = lambda uc, r: uc.reg_read(r); ret = lambda uc, v: uc.reg_write(UC_X86_REG_RAX, v)

# ---- tier0's own text functions
T = Uc(UC_ARCH_X86, UC_MODE_64); TP = pefile.PE(os.path.join(BIN, "tier0_20261124.dll"), fast_load=True); TP.parse_data_directories([0]); TB, timg = TP.OPTIONAL_HEADER.ImageBase, TP.get_memory_mapped_image()
T.mem_map(TB, (len(timg) + 0xfff) & ~0xfff, UC_PROT_ALL); T.mem_write(TB, timg); T.mem_map(STACK, 0x10_0000); T.mem_map(DONE, 0x1000); T.mem_write(DONE, b"\xf4"); T.mem_map(HEAP, 0x1_0000)
T.mem_map(TEB, 0x10000); T.mem_map(TLS, 0x10000); T.mem_write(TEB + 0x58, struct.pack("<Q", TEB + 0x1000)); T.mem_write(TEB + 0x1000, struct.pack("<Q", TLS) * 64); T.reg_write(UC_X86_REG_GS_BASE, TEB)
EXP = {e.name.decode(): TB + e.address for e in TP.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
def tier0(name, *a):
    sp = STACK + 0xf_0000 - 8; T.mem_write(sp, struct.pack("<Q", DONE)); T.reg_write(UC_X86_REG_RSP, sp)
    for r, v in zip((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), a): T.reg_write(r, v)
    T.emu_start(EXP[name], DONE); return T.reg_read(UC_X86_REG_RAX)
def text_at(uc, at):
    s = b""
    while at and (b := bytes(uc.mem_read(at, 1))) != b"\0": s += b; at += 1
    return s
# printed by the dll itself, loaded: under unicorn an exact tie goes up, natively to the even digit
import ctypes; NATIVE = ctypes.CDLL(os.path.join(BIN, "tier0_20261124.dll"), winmode=0)
def printed(fmt, bits):
    b = ctypes.create_string_buffer(512); NATIVE.V_snprintf(b, 512, fmt, ctypes.c_double(struct.unpack("<d", struct.pack("<Q", bits))[0])); return b.value
def stripped(s): T.mem_write(HEAP, s + b"\0"); tier0("V_StripExcessTrailingZeros", HEAP); return text_at(T, HEAP)
def number(s): T.mem_write(HEAP, s + b"\0"); tier0("V_atofloat32", HEAP); return T.reg_read(UC_X86_REG_XMM0) & 0xffffffff

# ---- what the dll imports: memory, and strings over tier0's functions
ROOM = [HEAP]
def room(n): at = ROOM[0]; ROOM[0] += (n + 0x1f) & ~0xf; u.mem_write(at, bytes((n + 0xf) & ~0xf)); return at
def kept(s): at = room(len(s) + 1); u.mem_write(at, s + b"\0"); return at
ALLOC = SCR + 0x100; u64(0x180467980, ALLOC); u64(ALLOC, ALLOC + 8); u64(ALLOC + 8, ALLOC + 0x10)
hook_import(ALLOC + 0x10 + 8, lambda uc: ret(uc, room(reg(uc, UC_X86_REG_RDX)))); hook_import(ALLOC + 0x10 + 0x20, lambda uc: ret(uc, room(reg(uc, UC_X86_REG_RDX)))); hook_import(ALLOC + 0x10 + 0x30, lambda uc: None)
def buffer(at): n = d32(at + 4); return text_at(u, at + 8 if n >> 30 & 1 else rd(at + 8) if n & 0x3fffffff else 0)
def refill(at, s): u.mem_write(at, struct.pack("<IIQ", d32(at) & 0xc0000000 | len(s), 0x80000000 | len(s) + 1, kept(s)))
def append(uc):
    at = reg(uc, UC_X86_REG_RCX); refill(at, buffer(at)[:d32(at) & 0x3fffffff] + printed(text_at(uc, reg(uc, UC_X86_REG_RDX)), reg(uc, UC_X86_REG_R8)))
def sincos(uc):
    assert xmm_f(0) == 0  # of the angles (0, 0, 0) alone
    put(reg(uc, UC_X86_REG_RDX), [0.0]); put(reg(uc, UC_X86_REG_R8), [1.0])
for slot, fn in {
    0x1804672a8: lambda uc: u64(reg(uc, UC_X86_REG_RCX), kept(printed(text_at(uc, reg(uc, UC_X86_REG_RDX)), reg(uc, UC_X86_REG_R8)))),  # CUtlString::Format
    0x180467960: lambda uc: u64(reg(uc, UC_X86_REG_RCX), kept(text_at(uc, reg(uc, UC_X86_REG_RDX)))),  # Set
    0x180467428: lambda uc: ret(uc, rd(reg(uc, UC_X86_REG_RCX))),  # GetForModify
    0x180467420: lambda uc: u64(reg(uc, UC_X86_REG_RCX), kept(buffer(reg(uc, UC_X86_REG_RDX)))),  # Acquire
    0x1804672b8: lambda uc: u64(reg(uc, UC_X86_REG_RCX), kept(bytes(uc.mem_read(reg(uc, UC_X86_REG_RDX), reg(uc, UC_X86_REG_R8) & 0xffffffff)))),  # SetDirect
    0x1804674c8: sincos,
    0x1804675a0: append, 0x1804678b0: lambda uc: None, 0x1804678d8: lambda uc: None, 0x1804678d0: lambda uc: None,  # AppendFormat, FreeMemoryBlock, Purge, Insert (only of names, for the log)
    0x180467418: lambda uc: (lambda at: uc.mem_write(at, stripped(text_at(uc, at)) + b"\0"))(reg(uc, UC_X86_REG_RCX)),
    0x180467410: lambda uc: uc.reg_write(UC_X86_REG_XMM0, number(text_at(uc, reg(uc, UC_X86_REG_RCX)))),
    0x1804673f8: lambda uc: ret(uc, 0), 0x1804673f0: lambda uc: ret(uc, 0),  # no subtype, a quiet log
}.items(): hook_import(slot, fn)
u.mem_write(0x1805e43b0, struct.pack("<8f", 0, 0, 0, 1, 0, 0, 0, 1))  # the identity (static init 0x180008d70)

WIDE = {2: 1, 5: 3, 9: 8}
VAR, DST, OUT, WANT, FULL = SCR + 0x1000, SCR + 0x1040, SCR + 0x1080, SCR + 0x10c0, SCR + 0x1100
def variant(at, t): u.mem_write(at, bytes(0x20)); u.mem_write(FULL, bytes(0x18)); call(0x18039e6b0, at); call(0x18039a7b0, FULL, t & 0xffffffff, 0); call(0x18039ec60, at, FULL)
def convert(src, t, dst): call(0x18039e6b0, dst); u.mem_write(WANT, bytes(0x18)); call(0x18039a7b0, WANT, t, 0); return call(0x180382f20, 0, WANT, src, 0, (dst,)) & 0xff
def once(t, v, entry):
    """The value written on the entry (null: not converted), then read as a float, a vector and a transform."""
    ROOM[0] = HEAP; variant(VAR, t); at = call(0x18039e830, VAR); u.mem_write(at, struct.pack("<%dI" % len(v), *v))
    if not convert(VAR, entry, DST): return None
    return [get(call(0x18039e830, OUT), n) if convert(DST, a, OUT) else None for a, n in WIDE.items()]

NUMBERS = [0.0, -0.0, 0.5, -0.5, 1.0, -1.0, 0.1, 1.4999999, 0.0078125, 0.0234375, -0.0078125, 1e-7, -1e-7, 123456.79, 16777216.0, 2147483520.0, 2147483648.0, -2147483648.0, -2147483904.0, 3e9, 1e20, 3.4028234663852886e38, -1e30, float("inf"), float("-inf"), float("-nan")]  # the NaN of SSE arithmetic
some = lambda: R.choice([R.choice(NUMBERS), F(R.uniform(-1, 1)), F(R.uniform(-2000, 2000)), F(R.gauss(0, 1) * 10 ** R.uniform(-6, 12))])
if __name__ == "__main__":
    out = []; ENTRIES = [*range(33)]; bad = {}
    for e in ENTRIES:
        for t, n in WIDE.items():
            for v in ([[x] for x in NUMBERS] + [[some()] for _ in range(60)] if t == 2 and e in (0, 1, 2, 3) else [[some() for _ in range(n)] for _ in range(24 if e in (3, 5, 9) else 1)]):
                try: b = [U32(x) for x in v]; out.append(dict(t=t, v=b, e=e, r=once(t, b, e)))
                except Exception as x: s = f"{t} on {e}: {x!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; bad[s] = bad.get(s, 0) + 1
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":")); print(len(out), "cases", bad or ""); print({(c["t"], c["e"]) for c in out if c["r"]})

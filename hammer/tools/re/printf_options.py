"""How printf rounds an exact tie in a running Hammer: the print options of tier0's CRT (docs/re/I_CLOSED_G21_ENTITIES.md 3c).
Loads the copy of tier0 (its entry point runs, 0x1802a269c), reads the options its start-up set, prints ties with V_snprintf
and V_vsnprintf, then once more with the bit 0x20 (standard rounding) cleared by hand in this process.

python tools/re/printf_options.py [tier0_20261112.dll | tier0_20261124.dll]
"""
import ctypes as C, os, sys
name, here = sys.argv[1] if len(sys.argv) > 1 else "tier0_20261112.dll", os.path.dirname(os.path.abspath(__file__))
path = os.path.join(here, "binaries", name)
t = C.WinDLL(path if os.path.exists(path) else os.path.join(r"D:\_cursor projects\cs2-hammer-browser\tools\re\binaries", name))
options, buf = C.c_uint64.from_address(t._handle + 0x3ab290), C.create_string_buffer(512)  # __local_stdio_printf_options 0x1800070a0
CASES = ((b"%g", 123456.5), (b"%g", 123457.5), (b"%g", 1234565.0), (b"%g", -1249.125), (b"%.2g", 0.125), (b"%.2f", 0.125))


def show():
    out = []
    for fmt, v in CASES:
        t.V_snprintf(C.c_void_p(C.addressof(buf)), C.c_int(512), C.c_char_p(fmt), C.c_double(v)); a = buf.value
        t.V_vsnprintf(C.c_void_p(C.addressof(buf)), C.c_int(512), C.c_char_p(fmt), C.byref(C.c_double(v)))
        assert a == buf.value; out.append(a.decode())
    return out


was = options.value
print(name, "options", hex(was), show())
options.value = was & ~0x20; print("without 0x20", show()); options.value = was

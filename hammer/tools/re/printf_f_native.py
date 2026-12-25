"""The expected values of web/src/lib/printf/printf-f.vectors.json: tier0_20261112.dll's V_vsnprintf "%.2f" called in a
loaded dll. (Run in unicorn without the dll's start-up code its CRT rounds an exact tie away from zero, because the
start-up sets the print options' standard rounding bit 0x20; a running Hammer rounds a tie to even.)

python tools/re/printf_f_native.py <vectors.json>   (keeps the file's inputs)
"""
import ctypes, json, os, struct, sys
t0 = ctypes.WinDLL(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "binaries", "tier0_20261112.dll"))
                   if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "binaries", "tier0_20261112.dll"))
                   else r"D:\_cursor projects\cs2-hammer-browser\tools\re\binaries\tier0_20261112.dll")
f = t0.V_vsnprintf
f.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p]
b = ctypes.create_string_buffer(512)
def fmt(x):
    f(ctypes.addressof(b), 512, b"%.2f", ctypes.addressof(ctypes.c_double(x)))
    return b.value.decode()
p = sys.argv[1]
old = json.load(open(p))
new = [[v, fmt(v)] for v, _ in old["cases"]]
print(sum(a != b for a, b in zip(old["cases"], new)), "of", len(new), "changed:", [n for o, n in zip(old["cases"], new) if o != n][:12])
json.dump({"tool": "tier0_20261112 V_vsnprintf %.2f called natively (tools/re/printf_f_native.py)", "cases": new}, open(p, "w", newline="\n"))

"""Read bytes of smartprops.dll 20261124 at a virtual address (static data: tables, constants, strings).

    python tools/re/smartprops/peread.py <va> <len> [struct fmt, e.g. 8f]   -> hex, or unpacked values
    python tools/re/smartprops/peread.py <va> s                             -> C string at va
"""
import os
import struct
import sys

import pefile

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries", "smartprops_20261124.dll")
if not os.path.exists(BIN):  # a worktree: the binaries are in the main checkout
    BIN = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries/smartprops_20261124.dll"
_PE = None


def pe():
    global _PE
    if _PE is None:
        _PE = pefile.PE(BIN, fast_load=True)
    return _PE


def read(va, n):
    p = pe()
    return p.get_data(va - p.OPTIONAL_HEADER.ImageBase, n)


def cstr(va):
    out = b""
    while True:
        c = read(va + len(out), 1)
        if c == b"\0":
            return out.decode("utf-8", "replace")
        out += c


if __name__ == "__main__":
    va = int(sys.argv[1], 16)
    if sys.argv[2] == "s":
        print(repr(cstr(va)))
    else:
        b = read(va, int(sys.argv[2], 0))
        print(struct.unpack("<" + sys.argv[3], b) if len(sys.argv) > 3 else b.hex(" "))

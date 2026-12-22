"""Disassemble smartprops_20261124.dll (or tier0 with -t) by address: python dis.py 0x18008d2c0 [nbytes]"""
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from pe import PE

def main():
    args = sys.argv[1:]
    path = None
    if args[0] == "-t":
        path = "D:/_cursor projects/cs2-hammer-browser/tools/re/binaries/tier0_20261124.dll"; args = args[1:]
    p = PE(path) if path else PE()
    a = int(args[0], 16); n = int(args[1], 0) if len(args) > 1 else 0x200
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    for ins in md.disasm(p.read(a, n), a):
        print("%x: %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))

if __name__ == "__main__":
    main()

"""Read bytes from smartprops_20261124.dll by virtual address (PE sections, no Ghidra needed)."""
import struct, sys
DLL = "D:/_cursor projects/cs2-hammer-browser/tools/re/binaries/smartprops_20261124.dll"

class PE:
    def __init__(self, path=DLL):
        self.d = open(path, "rb").read()
        e = struct.unpack_from("<I", self.d, 0x3c)[0]
        nsec = struct.unpack_from("<H", self.d, e + 6)[0]
        opt = struct.unpack_from("<H", self.d, e + 20)[0]
        self.base = struct.unpack_from("<Q", self.d, e + 24 + 24)[0]
        self.secs = []
        so = e + 24 + opt
        for i in range(nsec):
            name, vs, va, rs, ro = struct.unpack_from("<8sIIII", self.d, so + i * 40)
            self.secs.append((va, max(vs, rs), ro, rs))

    def read(self, addr, n):
        rva = addr - self.base
        for va, vs, ro, rs in self.secs:
            if va <= rva < va + vs:
                off = rva - va
                out = self.d[ro + off: ro + min(off + n, rs)]
                return out + b"\0" * (n - len(out))
        raise ValueError(hex(addr))

    def q(self, a): return struct.unpack("<Q", self.read(a, 8))[0]
    def i(self, a): return struct.unpack("<i", self.read(a, 4))[0]
    def cstr(self, a):
        b = self.read(a, 512); return b[:b.index(0)].decode("latin1")

if __name__ == "__main__":
    p = PE()
    a = int(sys.argv[1], 16); n = int(sys.argv[2], 0) if len(sys.argv) > 2 else 128
    b = p.read(a, n)
    for o in range(0, n, 16):
        print(hex(a + o), b[o:o + 16].hex(" "))

"""The oriented voxel field (navsystem.dll 20261124, 0x150 bytes; docs/re/NAV_TOOL.md §5.2, WP3) laid out in nav_emu's
unicorn memory, so the polygon builder's functions (0x18009d630 subtree) run on a field the port builds the same way.

Layout (web/src/lib/navgen/recast/oriented-field.ts): +0x48 bmin, +0x54 bmax, +0x78 cs, +0x7c maxClimb, +0x80
detailSampleDist, +0x84 detailMaxErrorSq, +0x88 border (short), +0x90 nx, +0x94 ny, +0x98 nz, +0xa0 columns
(CUtlVector of 0x20-byte CUtlHashtable<int, int>), +0xb8 cs2, +0xc0 cells (0x1b8 bytes), +0xe0 u16 max distance,
+0xe8 regions (0x50 bytes), +0x100 CUtlVector<byte>, +0x118 CUtlVector of 0x18-byte vertex vectors.
Columns are filled through the dll's own insert 0x1800881c0, so their slot order is the dll's.

A field description `F` (JSON): cs, cs2, maxClimb, detailSampleDist, bmin[3], bmax[3], nx, ny, nz, border,
cells: [{col, z, up[3], f1a4, h1a2, heightClass, faces: [[flag, flag1, [[i0, b4, b5, i8, bc, bd, be] x4]] x6]}]
(faces optional), columns: [[col, z, value], ...] in insert order.
"""
import struct
from nav_emu import NavEmu

INSERT = 0x1800881C0


def fmix32(k):
    h = k & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 0x85EBCA6B) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 0xC2B2AE35) & 0xFFFFFFFF
    return (h ^ (h >> 16)) & 0xFFFFFFFF


def vec_hdr(count, mem, alloc=None):
    return struct.pack("<iiQii", count, 0, mem, count if alloc is None else alloc, 0)


class OField:
    def __init__(self, emu: NavEmu, F):
        self.e = e = emu
        self.F = F
        fd = self.addr = e.malloc(0x150)
        e.u.mem_write(fd, b"\0" * 0x150)
        w = lambda off, fmt, *v: e.u.mem_write(fd + off, struct.pack(fmt, *v))
        w(0x48, "<3f", *F["bmin"])
        w(0x54, "<3f", *F.get("bmax", [0, 0, 0]))
        w(0x60, "<3f", *F["bmin"])
        w(0x6C, "<3f", *F.get("bmax", [0, 0, 0]))
        w(0x78, "<ffff", F["cs"], F.get("maxClimb", 0.0), F.get("detailSampleDist", 0.0), F.get("detailMaxErrorSq", 0.0))
        w(0x88, "<h", F.get("border", 0))
        w(0x8C, "<f", F.get("cosTol", 0.0))
        w(0x90, "<iii", F["nx"], F["ny"], F["nz"])
        w(0xB8, "<f", F["cs2"])
        w(0xD8, "<Q", fd + 0x90)  # 0x18008bdc0: +0xd8 = &+0x90 (the compaction 0x180099d50 reaches the columns by it)
        # columns
        n = F["nx"] * F["ny"]
        cols = e.malloc(n * 0x20)
        e.u.mem_write(cols, b"\0" * (n * 0x20))
        for c in range(n):
            e.u.mem_write(cols + c * 0x20 + 0x18, struct.pack("<i", 0x20))
        e.u.mem_write(fd + 0xA0, vec_hdr(n, cols))
        self.cols = cols
        z = e.malloc(4)
        v = e.malloc(4)
        ins = e.malloc(8)
        for col, zz, val in F.get("columns", []):
            e.u.mem_write(z, struct.pack("<i", zz))
            e.u.mem_write(v, struct.pack("<i", val))
            e.call(INSERT, cols + col * 0x20, z, v, fmix32(zz), ins)
        # cells
        cells = F["cells"]
        mem = e.malloc(max(len(cells), 1) * 0x1B8)
        for i, c in enumerate(cells):
            e.u.mem_write(mem + i * 0x1B8, self.pack_cell(c))
        e.u.mem_write(fd + 0xC0, vec_hdr(len(cells), mem))
        self.cells = mem

    @staticmethod
    def pack_cell(c):
        b = bytearray(0x1B8)
        struct.pack_into("<ii", b, 0, c["col"], c["z"])
        faces = c.get("faces") or [[0, 0, [[-1, 6, 0xFF, -1, 0, 0, 0]] * 4]] * 6
        for k, (flag, flag1, links) in enumerate(faces):
            o = 8 + k * 0x44
            b[o] = flag
            b[o + 1] = flag1
            for l, (i0, b4, b5, i8, bc, bd, be) in enumerate(links):
                struct.pack_into("<iBBxxiBBBx", b, o + 4 + l * 0x10, i0, b4, b5, i8, bc, bd, be)
        b[0x1A0] = c.get("failed", 0)
        b[0x1A1] = c.get("hasOpen", 0)
        struct.pack_into("<Hi3f", b, 0x1A2, c.get("h1a2", 0xFFFF), c.get("f1a4", 0), *c["up"])
        b[0x1B4] = c.get("heightClass", 0)
        return bytes(b)

    # --- contours (0x30: +0x00 raw vertices (16 bytes: cell, corner, region, border byte), +0x18 simplified
    # (16 bytes: raw index, float3 up)) ---
    def contour(self, raw, simp=()):
        e = self.e
        rb = [struct.pack("<iiiBxxx", *r) for r in raw]
        sb = [struct.pack("<i3f", s[0], *s[1]) for s in simp]
        rm = e.put(b"".join(rb)) if rb else 0
        sm = e.put(b"".join(sb) + b"\0" * 16) if True else 0
        return vec_hdr(len(rb), rm) + vec_hdr(len(sb), sm)

    def write_contour(self, at, raw, simp=()):
        self.e.u.mem_write(at, self.contour(raw, simp))

    def read_contour(self, at):
        e = self.e
        n, _, rm = struct.unpack("<iiQ", e.rd(at, 0x10))
        m, _, sm = struct.unpack("<iiQ", e.rd(at + 0x18, 0x10))
        raw = [list(struct.unpack("<iiiB", e.rd(rm + i * 16, 13))) for i in range(n)]
        simp = [[struct.unpack("<i", e.rd(sm + i * 16, 4))[0], list(struct.unpack("<3f", e.rd(sm + i * 16 + 4, 12)))]
                for i in range(m)]
        return {"raw": raw, "simp": simp}

    def u32(self, a):
        return struct.unpack("<I", self.e.rd(a, 4))[0]

    def i32(self, a):
        return struct.unpack("<i", self.e.rd(a, 4))[0]

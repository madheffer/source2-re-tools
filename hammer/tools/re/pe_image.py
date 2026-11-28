"""pe_image.py -- function chunks, references and build-independent fingerprints of an x64 PE.

Shared by verify_names.py (checks hand-kept addresses against one build) and fnmap.py (maps
addresses from one build to the next). PE-only: pefile + capstone, no Ghidra.

A *chunk* is a run of code with its own extent:
  - every RUNTIME_FUNCTION in .pdata (functions, and the cold/funclet fragments MSVC splits off;
    a fragment whose unwind info is chained records its parent in `parent`);
  - leaf functions without unwind info, found as direct call targets or as address-taken code
    (a DIR64 relocation that points at .text), decoded up to the first ret / unconditional jmp.

Each chunk gets
  - `norm`: blake2b of its bytes with every build-dependent field masked: rel32 call/jmp/jcc
    displacements, RIP-relative disp32, and bytes covered by base relocations, plus the content of
    each string and import it references (those are stable across builds);
  - `refs`: its outgoing references in instruction order, each (insn_offset, kind, target)
    with kind 'c' code, 'd' data, 's' C string (target = text), 'i' import (target = dll!name).
Two builds of an unchanged function have the same `norm` and the same ref kinds in the same order.
"""
import bisect
import re
import hashlib
import struct

import capstone
import pefile

IMAGE_BASE_DEFAULT = 0x180000000
_BRANCH_REL32 = {0xE8, 0xE9}
_DISP = re.compile(r"\+ (0x[0-9a-f]+)\]")


class Chunk:
    __slots__ = ("start", "end", "parent", "leaf", "norm", "refs", "ninsn", "tokens", "_nb")

    def __init__(self, start, end, parent=None, leaf=False):
        self.start, self.end, self.parent, self.leaf = start, end, parent, leaf
        self.norm = None
        self.refs = []
        self.ninsn = 0
        self.tokens = None

    @property
    def size(self):
        return self.end - self.start

    def __repr__(self):
        return "Chunk(%#x..%#x)" % (self.start, self.end)


class Image:
    """One PE build. Addresses are RVAs internally; `va()` / `rva()` convert."""

    def __init__(self, path):
        self.path = path
        self.pe = pefile.PE(path, fast_load=True)
        self.data = self.pe.__data__
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.size_of_image = self.pe.OPTIONAL_HEADER.SizeOfImage
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            self.sections.append((name, s.VirtualAddress, s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData),
                                  s.PointerToRawData, s.SizeOfRawData, s.Characteristics))
        self.code_ranges = [(a, b) for n, a, b, _, _, ch in self.sections if ch & 0x20000000]
        self._relocs()
        self._imports()
        self.chunks = []
        self.by_start = {}
        self._starts = []
        self.analyzed = False

    # ---- addressing -------------------------------------------------------------------------
    def va(self, rva):
        return self.base + rva

    def rva(self, va):
        return va - self.base if va >= self.base else va

    def section_of(self, rva):
        for n, a, b, *_ in self.sections:
            if a <= rva < b:
                return n
        return None

    def is_code(self, rva):
        return any(a <= rva < b for a, b in self.code_ranges)

    def off(self, rva):
        for n, a, b, raw, rawsz, _ in self.sections:
            if a <= rva < b:
                o = rva - a
                return raw + o if o < rawsz else None
        return None

    def read(self, rva, n):
        o = self.off(rva)
        return bytes(self.data[o:o + n]) if o is not None else b""

    def u64(self, rva):
        b = self.read(rva, 8)
        return struct.unpack("<Q", b)[0] if len(b) == 8 else None

    def cstring(self, rva, maxlen=512):
        """Printable ASCII/UTF-8 NUL-terminated string at rva (>= 2 chars), else None."""
        o = self.off(rva)
        if o is None:
            return None
        end = self.data.find(b"\0", o, o + maxlen)
        if end < 0 or end - o < 2:
            return None
        s = bytes(self.data[o:end])
        if any(c < 0x09 or (0x0d < c < 0x20) or c == 0x7f for c in s):
            return None
        try:
            return s.decode("utf-8")
        except UnicodeDecodeError:
            return None

    # ---- tables -----------------------------------------------------------------------------
    def _relocs(self):
        self.reloc = set()          # RVAs of DIR64 fixups
        d = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[5]
        o, end = self.off(d.VirtualAddress), None
        if o is None or not d.Size:
            return
        end = o + d.Size
        data = self.data
        while o + 8 <= end:
            page, size = struct.unpack_from("<II", data, o)
            if size < 8:
                break
            for i in range((size - 8) // 2):
                (e,) = struct.unpack_from("<H", data, o + 8 + 2 * i)
                if e >> 12 == 10:
                    self.reloc.add(page + (e & 0xFFF))
            o += size

    def _imports(self):
        self.iat = {}               # IAT slot RVA -> "dll!name"
        try:
            self.pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        except Exception:
            return
        for entry in getattr(self.pe, "DIRECTORY_ENTRY_IMPORT", []):
            dll = entry.dll.decode("ascii", "replace").lower()
            for imp in entry.imports:
                nm = imp.name.decode("ascii", "replace") if imp.name else "#%d" % imp.ordinal
                self.iat[imp.address - self.base] = dll + "!" + nm

    def _exports(self):
        d = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[0]
        o = self.off(d.VirtualAddress) if d.Size else None
        if o is None:
            return []
        import struct as _s
        nfun, _, afun = _s.unpack_from("<III", self.data, o + 20)[0], None, _s.unpack_from("<I", self.data, o + 28)[0]
        out = []
        for i in range(nfun):
            r = self.read(afun + 4 * i, 4)
            if len(r) == 4:
                v = _s.unpack("<I", r)[0]
                if v and self.is_code(v):
                    out.append(v)
        return out

    def pdata(self):
        d = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        o = self.off(d.VirtualAddress)
        out = []
        for i in range(d.Size // 12):
            b, e, u = struct.unpack_from("<III", self.data, o + 12 * i)
            if b and e > b:
                out.append((b, e, u))
        return out

    def _chain_parent(self, unwind_rva):
        """Begin RVA of the parent RUNTIME_FUNCTION if this unwind info is chained, else None."""
        h = self.read(unwind_rva, 4)
        if len(h) < 4:
            return None
        ver_flags, _, count, _ = h
        if not (ver_flags >> 3) & 0x4:      # UNW_FLAG_CHAININFO
            return None
        tail = unwind_rva + 4 + 2 * ((count + 1) & ~1)
        r = self.read(tail, 12)
        return struct.unpack("<III", r)[0] if len(r) == 12 else None

    # ---- analysis ---------------------------------------------------------------------------
    def analyze(self):
        if self.analyzed:
            return self
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        mdd = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        mdd.detail = True
        self._md, self._mdd = md, mdd
        for b, e, u in self.pdata():
            if b in self.by_start:
                continue
            c = Chunk(b, e, parent=self._chain_parent(u))
            self.chunks.append(c)
            self.by_start[b] = c
        self.chunks.sort(key=lambda c: c.start)
        self._starts = [c.start for c in self.chunks]
        for c in list(self.chunks):
            self._decode(c)
        # leaf functions: call targets, address-taken code and exports that start no chunk and fall
        # in none; repeated, since a leaf's own callees are leaves too
        cand = set(self._exports())
        for r in self.reloc:
            v = self.u64(r)
            if v and self.is_code(v - self.base) and not self.is_code(r):
                cand.add(v - self.base)
        scan = list(self.chunks)
        while True:
            for c in scan:
                for _, k, t in c.refs:
                    if k == "c":
                        cand.add(t)
            leaves = []
            for t in sorted(cand):
                if t in self.by_start or self.containing(t) is not None or not self.is_code(t):
                    continue
                c = Chunk(t, t, leaf=True)
                self._decode(c, leaf=True)
                if c.end > c.start:
                    leaves.append(c)
            cand = set()
            if not leaves:
                break
            for c in leaves:
                if c.start not in self.by_start:
                    self.by_start[c.start] = c
                    self.chunks.append(c)
            self.chunks.sort(key=lambda c: c.start)
            self._starts = [c.start for c in self.chunks]
            scan = leaves
        self.analyzed = True
        return self

    def containing(self, rva):
        """The chunk whose extent holds rva (None if none)."""
        i = bisect.bisect_right(self._starts, rva) - 1
        if i >= 0:
            c = self.chunks[i]
            if c.start <= rva < c.end:
                return c
        return None

    def _classify(self, t):
        if t in self.iat:
            return "i", self.iat[t]
        if self.is_code(t):
            return "c", t
        s = self.cstring(t)
        if s is not None and len(s) >= 3:
            return "s", s
        return "d", t

    def normbytes(self, c):
        """The masked bytes behind c.norm (decoded again; not cached)."""
        tmp = Chunk(c.start, c.end, c.parent, c.leaf)
        if not hasattr(self, '_md'):
            self._md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            self._mdd = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            self._mdd.detail = True
        self._decode(tmp, leaf=c.leaf, keep=True)
        return tmp._nb

    def _decode(self, c, leaf=False, keep=False):
        o = self.off(c.start)
        if o is None:
            return
        limit = (c.end - c.start) if not leaf else 0x400
        buf = bytes(self.data[o:o + limit])
        norm = bytearray(buf)
        refs, tokens = [], []
        pos, n = 0, 0
        md = self._md
        tables = []                     # (start, end) offsets of switch tables: data, not code
        while pos < len(buf):
            got = False
            for addr, size, mnem, ops in md.disasm_lite(buf[pos:], c.start + pos):
                got = True
                rel = addr - c.start
                tab = next((t for t in tables if t[0] <= rel < t[1]), None)
                if tab is not None:
                    pos = tab[1]
                    break
                n += 1
                ib = buf[rel:rel + size]
                target = None
                if size >= 5 and (ib[0] in _BRANCH_REL32 or (ib[0] == 0x0F and 0x80 <= ib[1] <= 0x8F)) and mnem[0] in "cj":
                    disp_at = rel + size - 4
                    target = addr + size + struct.unpack_from("<i", buf, disp_at)[0]
                    norm[disp_at:disp_at + 4] = b"\0\0\0\0"
                elif "rip" in ops:
                    ins = next(self._mdd.disasm(ib, addr), None)
                    if ins is not None and ins.disp_offset:
                        disp_at = rel + ins.disp_offset
                        target = addr + size + struct.unpack_from("<i", buf, disp_at)[0]
                        norm[disp_at:disp_at + 4] = b"\0\0\0\0"
                elif "ptr [" in ops and "+ 0x" in ops:
                    # image-relative disp32 (MSVC switch tables: [__ImageBase + idx*4 + rva])
                    m = _DISP.search(ops)
                    if m and 0x1000 <= int(m.group(1), 16) < self.size_of_image:
                        ins = next(self._mdd.disasm(ib, addr), None)
                        if ins is not None and ins.disp_offset and ins.disp_size == 4:
                            disp_at = rel + ins.disp_offset
                            t = struct.unpack_from("<I", buf, disp_at)[0]
                            norm[disp_at:disp_at + 4] = b"\0\0\0\0"
                            refs.append((rel, "d", t))
                            # a switch table later in this chunk: a dword table of RVAs (masked:
                            # its entries move with the code, and may point at split fragments)
                            # or a byte index table. Both are data and are not decoded.
                            if c.start <= t < c.start + len(buf) and t - c.start > rel:
                                k0 = k = t - c.start
                                if "*4" in ops.replace(" ", ""):
                                    while k + 4 <= len(buf):
                                        v = struct.unpack_from("<I", buf, k)[0]
                                        if not (self.is_code(v) and abs(v - c.start) < 0x100000):
                                            break
                                        norm[k:k + 4] = b"\0\0\0\0"
                                        k += 4
                                else:
                                    nxt = [a for a, _ in tables if a > k0]
                                    k = min(nxt) if nxt else len(buf)
                                if k > k0:
                                    tables.append((k0, k))
                for k in range(rel, rel + size):    # absolute (relocated) operands
                    if c.start + k in self.reloc:
                        v = struct.unpack_from("<Q", buf, k)[0] if k + 8 <= len(buf) else 0
                        norm[k:k + 8] = b"\0" * 8
                        if v >= self.base:
                            refs.append((rel, *self._classify(v - self.base)))
                        break
                if target is not None:
                    kind, val = self._classify(target)
                    refs.append((rel, kind, val))
                    if kind in "si":
                        tokens.append(kind + ":" + val)
                if leaf and (mnem == "ret" or mnem == "jmp" or mnem == "int3"):
                    pos = len(buf)
                    c.end = addr + size
                    break
                pos = rel + size
            if not got:
                pos += 1
        if leaf and c.end == c.start:
            c.end = c.start + pos
        h = hashlib.blake2b(bytes(norm[:c.end - c.start]), digest_size=16)
        for t in tokens:
            h.update(b"\x00" + t.encode("utf-8", "replace"))
        c.norm = h.hexdigest()
        if keep:
            c._nb = bytes(norm[:c.end - c.start])
        c.refs = refs
        c.ninsn = n
        c.tokens = tokens

    # ---- RTTI -------------------------------------------------------------------------------
    def rtti_vtables(self):
        """{decorated class name: [vtable RVA, ...]} from complete object locators."""
        out = {}
        rdata = [(a, b) for n, a, b, *_ in self.sections if n in (".rdata", ".data")]
        for r in self.reloc:
            if not any(a <= r < b for a, b in rdata):
                continue
            col = self.u64(r)
            if not col:
                continue
            col -= self.base
            h = self.read(col, 24)
            if len(h) < 24:
                continue
            sig, _, _, td, chd, selfr = struct.unpack("<IIIIII", h)
            if sig != 1 or selfr != col:
                continue
            name = self.cstring(td + 16)
            if name and name.startswith(".?A"):
                out.setdefault(name, []).append(r + 8)
        for v in out.values():
            v.sort()
        return out

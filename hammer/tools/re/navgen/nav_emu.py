"""Run navsystem.dll 20261124 functions in unicorn, to produce expected outputs for the navgen port's tests.

navsystem is mapped at its image base, tier0_20261124.dll relocated to TIER0_BASE; navsystem's tier0 imports point at
tier0's own code (V_cosd, V_cosf, UtlVectorMemory_CalcNewAllocationCount, ...), except the allocator: g_pMemAlloc is a
fake object whose Alloc / Realloc / Free (vtable +0x08 / +0x10 / +0x18) and UtlVectorMemory_Alloc /
MemAlloc_AllocFunc / MemAlloc_FreeFunc are a bump heap. Any other import stops the run with its name.

Struct helpers write the layouts the port names (docs/re/NAV_TOOL.md §8 WP4): CUtlVector (count +0x00, memory +0x08,
alloc count +0x10, grow flags +0x14), CNavGenPoly (0x88 bytes) / the 0x168-byte MergePolys poly, Vector64 positions.
"""
import os, struct
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import *

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
if not os.path.exists(os.path.join(BIN, "navsystem_20261124.dll")):
    BIN = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries"

TIER0_BASE = 0x2_0000_0000
STACK, STACK_SZ = 0x7000_0000, 0x40_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x4000_0000
STUBS = 0x7ff0_0000
DONE = 0x7fff_0000


def _load(name, base=None):
    pe = pefile.PE(os.path.join(BIN, name), fast_load=True)
    pe.parse_data_directories()
    if base is not None:
        pe.relocate_image(base)
    return pe


class NavEmu:
    def __init__(self):
        self.nav = _load("navsystem_20261124.dll")
        self.t0 = _load("tier0_20261124.dll", TIER0_BASE)
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        for pe in (self.nav, self.t0):
            img = pe.get_memory_mapped_image()
            base = pe.OPTIONAL_HEADER.ImageBase
            u.mem_map(base, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL)
            u.mem_write(base, img)
        u.mem_map(STACK, STACK_SZ)
        u.mem_map(HEAP, HEAP_SZ)
        u.mem_map(STUBS, 0x10000)
        u.mem_map(DONE, 0x1000)
        u.mem_write(DONE, b"\xf4")
        u.mem_write(STUBS, b"\xc3" * 0x10000)
        self.brk = HEAP
        self.sizes = {}
        self.reserve = {}
        t0exp = {e.name: TIER0_BASE + e.address for e in self.t0.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
        hooks = {
            b"UtlVectorMemory_Alloc": self.utl_alloc,
            b"MemAlloc_AllocFunc": self.alloc_rcx,
            b"MemAlloc_FreeFunc": self.free,
            b"CMemAllocSystemInitialize": self.free,  # sets up g_pMemAlloc: the fake one is already there
            b"Plat_FloatTime": self.zero_time,  # timing logs only
        }
        self.n_stub = 0
        # __chkstk 0x1800d6560 probes the stack through gs:[0x10] (no TEB here): the emu stack is committed already
        u.hook_add(UC_HOOK_CODE, lambda uc, a, n, d: self.ret(uc, uc.reg_read(UC_X86_REG_RAX)), begin=0x1800d6560,
                   end=0x1800d6560)
        # fake g_pMemAlloc: object at heap, vtable of stubs
        vt = self.malloc(0x400)
        for k in range(0x80):
            # vf 0x130 (38): the edge table 0x180056540 reports its static buffer (ptr, 2, 2); result unused
            fn = {1: self.alloc_rdx, 2: self.realloc_rdx, 3: self.free, 17: self.size_rdx, 38: self.free}.get(k, None)
            self.u.mem_write(vt + k * 8, struct.pack("<Q", self.stub(fn or self.unhandled("g_pMemAlloc vf %d" % k))))
        obj = self.malloc(0x10)
        self.u.mem_write(obj, struct.pack("<Q", vt))
        gvar = self.malloc(0x10)
        self.u.mem_write(gvar, struct.pack("<Q", obj))
        for e in self.nav.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                if i.name == b"g_pMemAlloc":
                    tgt = gvar
                elif i.name in hooks:
                    tgt = self.stub(hooks[i.name])
                elif b"tier0" in e.dll.lower() and i.name in (b"V_cosd", b"V_cosf", b"V_acosf", b"V_fpclassifyd",
                                                             b"UtlVectorMemory_CalcNewAllocationCount"):
                    tgt = t0exp[i.name]
                else:
                    tgt = self.stub(self.unhandled((e.dll + b"!" + (i.name or b"?")).decode()))
                self.u.mem_write(i.address, struct.pack("<Q", tgt))

    # --- stubs and heap ---
    def stub(self, fn):
        a = STUBS + self.n_stub * 16
        self.n_stub += 1
        self.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, data: fn(uc), begin=a, end=a)
        return a

    def unhandled(self, name):
        def f(uc):
            raise RuntimeError("unhandled import " + name)
        return f

    def ret(self, uc, rax):
        sp = uc.reg_read(UC_X86_REG_RSP)
        rip = struct.unpack("<Q", uc.mem_read(sp, 8))[0]
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RAX, rax)
        uc.reg_write(UC_X86_REG_RIP, rip)

    def malloc(self, n):
        # every block reserves 8x its size, so a grow (Realloc / UtlVectorMemory_Alloc) stays in place: the dll keeps
        # pointers into a CUtlVector across appends (0x18005ca90 marks polys after growing the vector)
        p = (self.brk + 15) & ~15
        self.brk = p + max(n * 8, 0x100)
        assert self.brk < HEAP + HEAP_SZ, "emu heap exhausted"
        self.sizes[p] = n
        self.reserve[p] = max(n * 8, 0x100)
        return p

    def grow(self, old, n):
        if old and n <= self.reserve.get(old, 0):
            self.sizes[old] = n
            return old
        p = self.malloc(n)
        if old:
            self.u.mem_write(p, bytes(self.u.mem_read(old, min(n, self.sizes.get(old, 0)))))
        return p

    def alloc_rcx(self, uc):
        self.ret(uc, self.malloc(uc.reg_read(UC_X86_REG_RCX)))

    def alloc_rdx(self, uc):
        self.ret(uc, self.malloc(uc.reg_read(UC_X86_REG_RDX)))

    def realloc_rdx(self, uc):
        self.ret(uc, self.grow(uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)))

    def zero_time(self, uc):
        uc.reg_write(UC_X86_REG_XMM0, 0)
        self.ret(uc, 0)

    def size_rdx(self, uc):  # vf 0x88: GetSize(ptr) (0x180056540 grows its buckets to it)
        self.ret(uc, self.sizes.get(uc.reg_read(UC_X86_REG_RDX), 0))

    def free(self, uc):
        self.ret(uc, 0)

    def utl_alloc(self, uc):
        # UtlVectorMemory_Alloc(void *mem, bool realloc, size_t new, size_t old)
        old, re, n, on = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        if (re & 0xff) and old:
            self.ret(uc, self.grow(old, n))
            return
        p = self.malloc(n)
        if old and on:
            uc.mem_write(p, bytes(uc.mem_read(old, min(n, on))))
        self.ret(uc, p)

    # --- calls ---
    def call(self, fn, *args, xmm=None, stack_f64=None, timeout_us=0):
        """Call fn(args...) with the Windows x64 convention. `args`: ints (pointers) or ('d', double) / ('f', float);
        the first four go to registers (rcx/xmm0 ...), the rest to the stack. Returns (rax, xmm0 bits)."""
        u = self.u
        sp = STACK + STACK_SZ - 0x2000
        rest = args[4:]
        sp -= 0x20 + 8 * len(rest)
        sp &= ~0xf
        for k, a in enumerate(rest):
            u.mem_write(sp + 0x20 + 8 * k, self._bits(a))
        sp -= 8
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.reg_write(UC_X86_REG_RSP, sp)
        ir = (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)
        xr = (UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)
        for k, a in enumerate(args[:4]):
            v = struct.unpack("<Q", self._bits(a))[0]
            if isinstance(a, tuple):
                u.reg_write(xr[k], v)
            else:
                u.reg_write(ir[k], v)
        try:
            u.emu_start(fn, DONE, timeout=timeout_us)
        except Exception as ex:
            rip = u.reg_read(UC_X86_REG_RIP)
            sp = u.reg_read(UC_X86_REG_RSP)
            top = struct.unpack("<Q", u.mem_read(sp, 8))[0]
            raise RuntimeError("emu stop at rip=%x [rsp]=%x: %s" % (rip, top, ex))
        if timeout_us and u.reg_read(UC_X86_REG_RIP) != DONE:
            raise TimeoutError("emu timeout at rip=%x" % u.reg_read(UC_X86_REG_RIP))
        return u.reg_read(UC_X86_REG_RAX), u.reg_read(UC_X86_REG_XMM0) & 0xffffffffffffffff

    @staticmethod
    def _bits(a):
        if isinstance(a, tuple):
            return struct.pack("<d", a[1]) if a[0] == "d" else struct.pack("<f", a[1]) + b"\0" * 4
        return struct.pack("<Q", a & 0xffffffffffffffff)

    # --- memory helpers ---
    def put(self, data):
        p = self.malloc(len(data))
        self.u.mem_write(p, data)
        return p

    def rd(self, a, n):
        return bytes(self.u.mem_read(a, n))

    def utlvec(self, elems, size):
        """A CUtlVector of `elems` (bytes each `size` long) at a new 0x18-byte header."""
        mem = self.put(b"".join(elems)) if elems else 0
        return self.put(struct.pack("<iiQii", len(elems), 0, mem, len(elems), 0) + b"\0" * 4)

    def utlvec_at(self, hdr, elems, size):
        mem = self.put(b"".join(elems)) if elems else 0
        self.u.mem_write(hdr, struct.pack("<iiQii", len(elems), 0, mem, len(elems), 0))

    def read_utlvec(self, hdr, size):
        n, _, mem = struct.unpack("<iiQ", self.rd(hdr, 0x10))
        return [self.rd(mem + i * size, size) for i in range(n)]


# CNavGenPoly / 0x168-byte poly
def pack_poly(p, big=False):
    """p: {count, verts, normal, b40, i44, b62, removed, i04, i64, box} -> bytes (0x88 or 0x168)."""
    cap = 0x40 if big else 5
    size = 0x168 if big else 0x88
    b = bytearray(size)
    struct.pack_into("<ii", b, 0, p["count"], p.get("i04", -1))
    b[8] = 1 if p.get("removed") else 0
    box = p.get("box") or [0.0] * 6
    struct.pack_into("<6d", b, 0x10, *box)
    b[0x40] = p.get("b40", 0)
    struct.pack_into("<i", b, 0x44, p.get("i44", 0))
    struct.pack_into("<3d", b, 0x48, *p["normal"])
    struct.pack_into("<H", b, 0x60, cap)
    b[0x62] = p.get("b62", 0)
    struct.pack_into("<i", b, 0x64, p.get("i64", -1))
    v = p["verts"]
    struct.pack_into("<%di" % len(v), b, 0x68, *v)
    return bytes(b)


def unpack_poly(b):
    n, i04 = struct.unpack_from("<ii", b, 0)
    nv = min(n, (len(b) - 0x68) // 4 if len(b) > 0x88 else 6)
    return {
        "count": n, "i04": i04, "removed": b[8] != 0, "b40": b[0x40], "i44": struct.unpack_from("<i", b, 0x44)[0],
        "normal": list(struct.unpack_from("<3d", b, 0x48)), "s60": struct.unpack_from("<H", b, 0x60)[0],
        "b62": b[0x62], "i64": struct.unpack_from("<i", b, 0x64)[0],
        "verts": list(struct.unpack_from("<%di" % nv, b, 0x68)),
    }


def pack_positions(pos):
    return [struct.pack("<3d", *pos[i:i + 3]) for i in range(0, len(pos), 3)]


def unpack_positions(elems):
    out = []
    for e in elems:
        out.extend(struct.unpack("<3d", e))
    return out


# CNavGenPoly +0x80 connection list (0x4a8 bytes, ctor 0x18004b820): entries (0x68 each) at +0x000, slots at +0x358,
# five edge lists at +0x390 + e*0x38; each a CUtlVectorFixedGrowable<_, 8> (count, data, alloc, flags 0x80000000 =
# inline storage, then the inline elements). Doubles travel as hex bit strings ("%016x") so NaN / unwritten bytes survive
# JSON.
CONN_SIZE = 0x4a8
CONN_EDGE_LISTS = 5


def f64hex(b, off):
    return "%016x" % struct.unpack_from("<Q", b, off)[0]


def hexf64(h):
    return struct.pack("<Q", int(h, 16))


def _fixed_vec(e, base, elems, esize, inline_off):
    """Write a fixed-growable vector header at base (data inline when it fits, else a heap block)."""
    n = len(elems)
    if n <= 8:
        data, alloc, flags = inline_off, 8, 0x80000000
        if n:
            e.u.mem_write(inline_off, b"".join(elems))
    else:
        data, alloc, flags = e.put(b"".join(elems)), n, 0
    e.u.mem_write(base, struct.pack("<iiQiI", n, 0, data, alloc, flags))


def pack_conn_entry(c):
    b = bytearray(0x68)
    struct.pack_into("<iiii", b, 0, c["poly"], c["edge"], c["other"], c["otherEdge"])
    for off, key in ((0x10, "len"), (0x18, "start"), (0x38, "otherLen"), (0x40, "otherStart")):
        if c.get(key) is not None:
            b[off:off + 8] = hexf64(c[key])
    for off, key in ((0x20, "mid"), (0x48, "otherMid")):
        if c.get(key) is not None:
            for k in range(3):
                b[off + 8 * k:off + 8 * k + 8] = hexf64(c[key][k])
    b[0x60] = c.get("flag", 0)
    return bytes(b)


def pack_conn(e, conn):
    """A 0x4a8-byte list from {entries: [...], slots: [...], edgeLists: [[...] x5]}; returns its address."""
    p = e.put(b"\0" * CONN_SIZE)
    _fixed_vec(e, p, [pack_conn_entry(c) for c in conn["entries"]], 0x68, p + 0x18)
    _fixed_vec(e, p + 0x358, [struct.pack("<i", s) for s in conn["slots"]], 4, p + 0x370)
    for k in range(CONN_EDGE_LISTS):
        base = p + 0x390 + k * 0x38
        _fixed_vec(e, base, [struct.pack("<i", s) for s in conn["edgeLists"][k]], 4, base + 0x18)
    return p


def unpack_conn(e, p):
    if p == 0:
        return None

    def vec(base, esize):
        n, _, data = struct.unpack("<iiQ", e.rd(base, 0x10))
        return [e.rd(data + k * esize, esize) for k in range(n)]

    ents = []
    for b in vec(p, 0x68):
        poly, edge, other, oedge = struct.unpack_from("<iiii", b, 0)
        ents.append({
            "poly": poly, "edge": edge, "other": other, "otherEdge": oedge, "len": f64hex(b, 0x10),
            "start": f64hex(b, 0x18), "mid": [f64hex(b, 0x20 + 8 * k) for k in range(3)],
            "otherLen": f64hex(b, 0x38), "otherStart": f64hex(b, 0x40),
            "otherMid": [f64hex(b, 0x48 + 8 * k) for k in range(3)], "flag": b[0x60],
        })
    return {
        "entries": ents,
        "slots": [struct.unpack("<i", x)[0] for x in vec(p + 0x358, 4)],
        "edgeLists": [[struct.unpack("<i", x)[0] for x in vec(p + 0x390 + k * 0x38, 4)] for k in range(CONN_EDGE_LISTS)],
    }


def pack_poly_conn(e, p):
    """pack_poly plus the +0x80 connection list (p["conn"]) and the +0x10 box when given."""
    b = bytearray(pack_poly(p))
    if p.get("conn"):
        struct.pack_into("<Q", b, 0x80, pack_conn(e, p["conn"]))
    return bytes(b)


def unpack_poly_conn(e, b):
    r = unpack_poly(b)
    r["box"] = list(struct.unpack_from("<6d", b, 0x10))
    r["conn"] = unpack_conn(e, struct.unpack_from("<Q", b, 0x80)[0])
    return r


def pack_records(recs):
    """16-byte vertex records: {dir: [x, y, z] floats or None, isDefault}."""
    out = []
    for r in recs:
        d = r.get("dir") or [0.0, 0.0, 0.0]
        out.append(struct.pack("<3fB3x", *d, 1 if r["isDefault"] else 0))
    return out


def unpack_records(elems):
    return [{"dir": list(struct.unpack_from("<3f", x, 0)), "isDefault": x[12] != 0} for x in elems]


def pack_markup(m):
    """A 0x50-byte input +0x90 markup volume: local min / max, float matrix3x4, attribute index, flag byte."""
    b = bytearray(0x50)
    struct.pack_into("<3f3f12fi", b, 0, *m["localMin"], *m["localMax"], *m["xform"], m.get("attribute", -1))
    b[0x4c] = m.get("flag", 0)
    return bytes(b)

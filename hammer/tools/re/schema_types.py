"""schema_types.py -- the compound field types of a Source 2 module's schema, by emulating its own code.

Field types are filled at install time by code, so they are recovered by running that code (unicorn)
against a recording schema system:

* The module's common-type table (CSchemaRegistration_<module> vtbl[0], phase 0; particles.dll
  20261124: 0x1800ddf30) asks the scope for builtins, atomics and declared classes/enums and stores
  each handle in a .data table (particles: 0x18065a5f0). A field type tagged 0xf000000000000000|i is
  entry i of that table.
* Each class's setup fn (record +0x68, op 0, rdx = record) asks the scope for the rest and stores the
  handles into its field array.

Every object the code talks to is a recording stub: a virtual call returns a new handle object (its
vtable is stubs too) and, when the call passes an out pointer in rdx, writes the handle there and
returns rdx, the scope's convention. The handle remembers (slot, arguments), and describe() turns
the slots into type names (SLOTS, checked against the calls' argument shapes).
"""
import struct

from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, UC_PROT_ALL
from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9,
                               UC_X86_REG_RSP, UC_X86_REG_RIP)

STUB = 0x7000_0000_0000        # one stub per (object kind, vtable slot)
OBJ = 0x7100_0000_0000         # handle objects: +0 vtbl
STACK = 0x7200_0000_0000
STACK_SIZE = 0x100000
RET = 0x7300_0000_0000         # top-level return address
HEAP = 0x7500_0000_0000        # bump heap behind the fake tier0 g_pMemAlloc
HEAP_SIZE = 0x4000000
NSLOT = 0x80

# CSchemaSystemTypeScope slots as the module code calls them, arguments after `out`, read from the
# call sites (describe() below): 0x28 builtin(index), 0x30 ptr(T), 0x38 atomic(name, size, align),
# 0x40 atomic_t(name, size, align, T), 0x48 collection(name, size, align, elem size, T, 0, fn),
# 0x50 atomic_tt(name, size, align, T1, T2), 0x60 class(name), 0x68 enum(name),
# 0x70 fixed_array(T, count, ..), 0x80 bitfield(bits).
SLOTS = {0x28: "builtin", 0x60: "class", 0x68: "enum"}


class Recorder:
    def __init__(self, im):
        self.im = im
        self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        base = im.base
        size = (len(im.img) + 0xFFFF) & ~0xFFFF
        self.u.mem_map(base, size, UC_PROT_ALL)
        self.u.mem_write(base, im.img)
        self.u.mem_map(STUB, 0x100000, UC_PROT_ALL)
        self.u.mem_write(STUB, b"\xc3" * 0x100000)
        self.u.mem_map(OBJ, 0x4000000, UC_PROT_ALL)
        self.u.mem_map(STACK, STACK_SIZE, UC_PROT_ALL)
        self.u.mem_map(RET, 0x1000, UC_PROT_ALL)
        self.u.mem_map(HEAP, HEAP_SIZE, UC_PROT_ALL)
        self.heap, self.sizes = HEAP, {}
        self.u.mem_write(RET, b"\xf4")
        self.objs = []           # handle descriptions
        self.kind_vt = {}
        self.imports = self._patch_imports()
        if hasattr(self, "_memalloc_iat"):
            ma = self.new({"memalloc": True}, "memalloc")
            cell = self.new({"memalloc_ptr": True}, "cell")
            self.u.mem_write(cell, struct.pack("<Q", ma))
            self.u.mem_write(self._memalloc_iat, struct.pack("<Q", cell))
        self.u.hook_add(UC_HOOK_CODE, self._on_stub, begin=STUB, end=STUB + 0x100000)
        self.u.hook_add(UC_HOOK_MEM_UNMAPPED, self._on_unmapped)
        self.fault = None

    def _patch_imports(self):
        """Every IAT slot points at a stub that returns 0 (the setup code calls no imports we rely on)."""
        names = {}
        pe = self.im.pe
        pe.parse_data_directories(directories=[1])
        slot = 0x8000
        for d in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
            for i in d.imports:
                n = (i.name or b"?").decode()
                if n == "g_pMemAlloc":
                    # data import: IMemAlloc** -> a recording object handled in _on_stub
                    self._memalloc_iat = i.address
                    continue
                addr = STUB + slot
                self.u.mem_write(i.address, struct.pack("<Q", addr))
                names[addr] = (d.dll.decode() + "!" + n)
                slot += 1
        return names

    def alloc(self, n):
        n = max(int(n), 1)
        p = (self.heap + 15) & ~15
        self.heap = p + n
        self.sizes[p] = n
        return p

    def _memalloc(self, slot, rdx, r8):
        """tier0 IMemAlloc as the module calls it: 0x10 Realloc(p, n), 0x88 GetSize(p),
        0x08/0x00 Alloc(n), 0x18/0x20 Free(p), 0x68 Alloc(tag in dl, n) (0x180413280)."""
        if slot == 0x68:
            return self.alloc(r8)
        if slot in (0x00, 0x08):
            return self.alloc(rdx)
        if slot == 0x10:
            p = self.alloc(r8)
            if rdx in self.sizes:
                self.u.mem_write(p, bytes(self.u.mem_read(rdx, min(self.sizes[rdx], r8))))
            return p
        if slot == 0x88:
            return self.sizes.get(rdx, 0)
        self.unknown_alloc = getattr(self, "unknown_alloc", set()) | {slot}
        return 0

    def vtable(self, kind):
        if kind not in self.kind_vt:
            k = len(self.kind_vt)
            vt = OBJ + 0x3F00000 + k * NSLOT * 8
            self.u.mem_write(vt, b"".join(struct.pack("<Q", STUB + (k * NSLOT + s) * 8) for s in range(NSLOT)))
            self.kind_vt[kind] = vt
        return self.kind_vt[kind]

    def new(self, desc, kind="type"):
        n = len(self.objs)
        addr = OBJ + n * 0x100
        self.u.mem_write(addr, struct.pack("<Q", self.vtable(kind)) + b"\0" * 0xF8)
        self.objs.append(desc)
        return addr

    def obj(self, addr):
        if OBJ <= addr < OBJ + 0x3F00000 and (addr - OBJ) % 0x100 == 0:
            return self.objs[(addr - OBJ) // 0x100]
        return None

    def _on_unmapped(self, uc, access, addr, size, value, data):
        self.fault = hex(addr)
        return False

    def _arg(self, k):
        sp = self.u.reg_read(UC_X86_REG_RSP)
        return struct.unpack("<Q", self.u.mem_read(sp + 8 * k, 8))[0]

    def _str(self, va):
        return self.im.s(va) if self.im.ok(va) else None

    def _on_stub(self, uc, addr, size, data):
        if addr in self.imports:
            self._ret(0)
            return
        idx = (addr - STUB) // 8
        kind_no, slot = divmod(idx, NSLOT)
        kind = [k for k, v in self.kind_vt.items() if (v - (OBJ + 0x3F00000)) // (NSLOT * 8) == kind_no][0]
        rcx, rdx, r8, r9 = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        stack = [self._arg(k) for k in range(5, 10)]   # [rsp+0x28..] after the return address
        this = self.obj(rcx)
        if kind == "memalloc":
            self._ret(self._memalloc(slot * 8, rdx, r8))
            return
        if kind == "system":
            # vtbl[0x60](module name, 0) -> the module's type scope
            self._ret(self.scope)
            return
        out = STACK <= rdx < STACK + STACK_SIZE
        args = [r8, r9] + stack if out else [rdx, r8, r9] + stack
        desc = {"on": kind, "slot": slot * 8, "this": this, "args": args}
        h = self.new(desc)
        if out:
            uc.mem_write(rdx, struct.pack("<Q", h))
            self._ret(rdx)
        else:
            self._ret(h)

    def _ret(self, value):
        u = self.u
        sp = u.reg_read(UC_X86_REG_RSP)
        rip = struct.unpack("<Q", u.mem_read(sp, 8))[0]
        u.reg_write(UC_X86_REG_RSP, sp + 8)
        u.reg_write(UC_X86_REG_RAX, value)
        u.reg_write(UC_X86_REG_RIP, rip)

    def call(self, fn, rcx=0, rdx=0, r8=0, r9=0):
        u = self.u
        sp = STACK + STACK_SIZE - 0x1000
        u.mem_write(sp, struct.pack("<Q", RET))
        for r, v in ((UC_X86_REG_RSP, sp), (UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx),
                     (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)):
            u.reg_write(r, v)
        self.fault = None
        try:
            u.emu_start(fn, RET, count=2_000_000)
        except UcError as e:
            return "%s at %s (fault %s)" % (e, hex(u.reg_read(UC_X86_REG_RIP)), self.fault)
        return None

    def setup(self, system_ptr_va):
        """A schema system object whose scope lookup returns the recording scope."""
        self.scope = self.new({"scope": True}, "scope")
        sysobj = self.new({"system": True}, "system")
        self.u.mem_write(system_ptr_va, struct.pack("<Q", sysobj))
        return sysobj

    def q(self, va):
        return struct.unpack("<Q", self.u.mem_read(va, 8))[0]


def describe(rec, h, depth=0):
    """A type handle as a C++-ish type name."""
    d = rec.obj(h)
    if d is None:
        return "?%x" % h
    if depth > 8:
        return "..."
    slot, a = d["slot"], d["args"]
    s = rec._str
    kind = SLOTS.get(slot)
    t = lambda v: describe(rec, v, depth + 1)
    if kind == "builtin":
        from schema_dump import BUILTIN
        k = a[0] & 0xFF
        return BUILTIN[k] if k < len(BUILTIN) else "builtin%d" % k
    if kind in ("class", "enum"):
        return s(a[0]) or "?"
    if slot == 0x30:                      # ptr(T)
        return t(a[0]) + "*"
    if slot == 0x38:                      # atomic(name, size, align)
        return s(a[0])
    if slot == 0x40:                      # atomic_t(name, size, align, T)
        return "%s<%s>" % (s(a[0]), t(a[3]))
    if slot == 0x48:                      # atomic_collection(name, size, align, elem size, T, ..)
        return "%s<%s>" % (s(a[0]), t(a[4]))
    if slot == 0x50:                      # atomic_tt(name, size, align, T1, T2)
        return "%s<%s, %s>" % (s(a[0]), t(a[3]), t(a[4]))
    if slot == 0x70:                      # fixed_array(T, count, ..)
        return "%s[%d]" % (t(a[0]), a[1] & 0xFFFFFFFF)
    if slot == 0x80:                      # bitfield(bits)
        return "bitfield:%d" % (a[0] & 0xFF)
    return "slot%x(%s)" % (slot, ",".join(hex(v) for v in a[:4]))


def common_table(rec, reg_vtbl_fn, table_va, count):
    """Run the registration's phase 0 and read the module's common-type table."""
    err = rec.call(reg_vtbl_fn, rcx=0, rdx=0, r8=0, r9=0)
    out = []
    for k in range(count):
        h = rec.q(table_va + 8 * k)
        out.append(describe(rec, h) if h else None)
    return out, err


def fill(im, reg, classes):
    """Set each field's "type" in one registration's classes from the module's own code."""
    rec = Recorder(im)
    rec.setup(reg["system_ptr"])
    tbl, err = common_table(rec, reg["phase_fn"], reg["common"], reg["common_count"])
    common = {k: v for k, v in enumerate(tbl) if v}
    for c in classes:
        r = int(c["rec"], 16)
        fp = im.q(r + 0x30)
        rec.u.mem_write(r + 0x50, struct.pack("<Q", rec.scope))
        e = rec.call(int(c["setup"], 16), rcx=0, rdx=r)
        if e:
            c["setup_error"] = e
        for k, f in enumerate(c["fields"]):
            t = rec.q(fp + 0x20 * k + 8)
            if t >> 60 == 0xF:
                f["type"] = common.get(t & 0xFFFF, "common%d" % (t & 0xFFFF))
            elif t:
                f["type"] = describe(rec, t)
    return common, err


def find_registration(im):
    """Each CSchemaRegistration_<lib> (RTTI) has one virtual, fn(this, system, phase, err):
    phase 0 calls the common-type builder (first call), phase 1 calls system->vtbl[0x108](dll, lib,
    common table, common count, enum table), phase 2 vtbl[0x110](..., class table), phase 3
    vtbl[0x118](class table). Tables are null-terminated arrays of record pointers. Read by
    disassembling the virtual and tracking lea/mov into r9 and [rsp+0x20/0x28]."""
    import capstone
    from capstone import x86 as X
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    mangled = b".?AVCSchemaRegistration_"
    vts = []
    at = im.img.find(mangled)
    while at >= 0:
        nm = im.img[at + 4:im.img.find(b"@@", at)].decode()
        td = struct.pack("<I", at - 0x10)
        col = im.img.find(td)
        while col >= 0:
            c = col - 12
            if c >= 0 and struct.unpack_from("<I", im.img, c)[0] == 1 and struct.unpack_from("<I", im.img, c + 20)[0] == c:
                v = im.img.find(struct.pack("<Q", im.base + c))
                if v >= 0:
                    vts.append((nm, im.base + v + 8))
            col = im.img.find(td, col + 4)
        at = im.img.find(mangled, at + 1)
    regs = []
    for nm, vt in vts:
        fn = im.q(vt)
        code = im.img[fn - im.base: fn - im.base + 0x400]   # smartprops 0x18006d9b0 reaches phase 3 at +0x29a
        regv, stackv, r = {}, {}, {"name": nm, "vtbl": hex(vt), "fn": hex(fn)}
        for ins in md.disasm(code, fn):
            ops = ins.operands
            if ins.mnemonic == "lea" and ops[1].mem.base == X.X86_REG_RIP:
                regv[ops[0].reg] = ins.address + ins.size + ops[1].mem.disp
            elif ins.mnemonic == "mov" and len(ops) == 2 and ops[0].type == X.X86_OP_MEM and ops[0].mem.base == X.X86_REG_RSP:
                stackv[ops[0].mem.disp] = regv.get(ops[1].reg) if ops[1].type == X.X86_OP_REG else (ops[1].imm if ops[1].type == X.X86_OP_IMM else None)
            elif ins.mnemonic == "jne" and "jne" not in r:
                r["jne"] = True   # `test phase; jne` -- the call right after it is phase 0's builder
            elif ins.mnemonic == "call" and ops[0].type == X.X86_OP_IMM and "jne" in r and "phase_fn" not in r:
                r["phase_fn"] = ops[0].imm
            elif ins.mnemonic == "call" and ops[0].type == X.X86_OP_MEM:
                d = ops[0].mem.disp
                if d == 0x108:
                    r["common"], r["common_count"], r["enum_table"] = regv.get(X.X86_REG_R9), stackv.get(0x20), stackv.get(0x28)
                elif d == 0x118:
                    r["class_table"] = regv.get(X.X86_REG_RDX)
            if ins.mnemonic == "ret" and "class_table" in r:
                break
            if ins.mnemonic == "int3":
                break
        if "phase_fn" not in r:
            # phase 0 inlined into the virtual (modeldoc_editor 0x18029da40): `test r8d; jne` falls
            # through into the builder, so the virtual itself (called with phase 0) is the builder
            r["phase_fn"] = fn
        # the builder loads the schema system from .data first
        body = im.img[r["phase_fn"] - im.base: r["phase_fn"] - im.base + 0x40]
        for ins in md.disasm(body, r["phase_fn"]):
            o = ins.operands
            if ins.mnemonic == "mov" and o[1].type == X.X86_OP_MEM and o[1].mem.base == X.X86_REG_RIP:
                r["system_ptr"] = ins.address + ins.size + o[1].mem.disp
                break
        r.pop("jne", None)
        regs.append(r)
    return regs


def table(im, va):
    out = []
    while va and im.q(va):
        out.append(im.q(va))
        va += 8
    return out

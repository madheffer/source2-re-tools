"""modeldoc_attrs.py -- every ModelDoc node class's tool attributes, by running modeldoc_editor.dll's own code.

Each CModelDocNode subclass has a static attribute-list builder at vtable slot 7 (0x38;
CModelDocRenderMeshFile 0x18061de00, CModelDocNode 0x1805f4b20). It calls its base class's builder
first, then appends pointers to function-local static CBaseConcreteToolAttr<> objects to a
CUtlVector<IToolAttr*> {int size; T* mem; int alloc; int flags} passed in rdx. Each object is built
once behind a thread-safe static guard (_Init_thread_header 0x180bf5d90 / _Init_thread_footer
0x180bf5d24, epoch in TLS block +0x218):

  +0x00 vtable (RTTI: CConcreteToolAttr*<Owner, T> -> the C++ value type)
  +0x08 key         (CUtlString, the KV3 key: "import_scale")
  +0x10 owner class ("CModelDocRenderMeshFileBase")
  +0x18 library     ("modeldoc_editor")
  +0x20 help key    ("%s.%s.%s" % ("modeldocattr", owner, key) -> "modeldocattr.CModelDoc...Base.import_scale")
  +0x38 display name ("Import Scale", set in a second guarded block)

The objects live in .data, so after the run they are read straight from emulator memory. Metadata
setters (0x180b03040(attr, id, value) ...) run natively; their effect is read back as raw bytes of the
object (attr_raw) until the field layout is named.

usage: python modeldoc_attrs.py [--dll binaries/modeldoc_editor_20261124.dll] --out out/modeldoc_attrs.json
"""
import argparse
import json
import struct

from unicorn import UcError, UC_HOOK_CODE as UC_HOOK_CODE_
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RAX as _RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9

import schema_types
from schema_dump import Image
from schema_types import Recorder, RET, STACK, STACK_SIZE

TLS = 0x7600_0000_0000
SLOT_BUILD_ATTRS = 7
SLOT_TYPE_INFO = 31
TYPE_INFO_SIZE = 0x140
ATTR_DUMP = 0x300


class AttrRecorder(Recorder):
    """Recorder with the tier0 imports the attribute builders call implemented."""

    def __init__(self, im, init_header, init_footer):
        super().__init__(im)
        self.by_name = {v.split("!", 1)[1]: k for k, v in self.imports.items()}
        u = self.u
        # gs:[0x58] -> TLS slot array; [array + idx*8] -> block; block+0x218 = init epoch (INT_MIN: never initialised)
        u.mem_map(TLS, 0x10000)
        blk = TLS + 0x1000
        u.mem_write(TLS + 0x100, struct.pack("<Q", blk) * 0x100)   # any tls index -> blk
        u.mem_write(blk + 0x218, struct.pack("<i", -0x80000000))
        u.msr_write(0xC0000101, TLS)          # IA32_GS_BASE
        u.mem_write(TLS + 0x58, struct.pack("<Q", TLS + 0x100))
        self.special = {init_header: "init_header", init_footer: "init_footer"}
        self.ctor_outs = set()
        u.hook_add(UC_HOOK_CODE_, self._on_ctor, begin=DESC_CTOR, end=DESC_CTOR)
        u.hook_add(UC_HOOK_CODE_, self._on_ctor, begin=DESC_COPY, end=DESC_COPY)
        from unicorn import UC_HOOK_CODE
        for a in self.special:
            u.hook_add(UC_HOOK_CODE, self._on_special, begin=a, end=a)
        self.missing = {}

    def cstr(self, va, n=512):
        if not va:
            return None
        try:
            b = bytes(self.u.mem_read(va, n))
        except UcError:
            return None
        return b.split(b"\0", 1)[0].decode("utf-8", "replace")

    def _set_string(self, dst, src):
        s = self.cstr(src) if src else None
        if s is None:
            self.u.mem_write(dst, struct.pack("<Q", 0))
            return
        p = self.alloc(len(s.encode()) + 1)
        self.u.mem_write(p, s.encode() + b"\0")
        self.u.mem_write(dst, struct.pack("<Q", p))

    def _format(self, fmt, args):
        out, k, i = [], 0, 0
        while i < len(fmt):
            c = fmt[i]
            if c == "%" and i + 1 < len(fmt):
                f = fmt[i + 1]
                i += 2
                if f == "%":
                    out.append("%")
                    continue
                v = args[k]
                k += 1
                out.append(self.cstr(v) or "" if f == "s" else str(v & 0xFFFFFFFF if f in "du" else v))
                continue
            out.append(c)
            i += 1
        return "".join(out)

    def _on_ctor(self, uc, addr, size, data):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        if self.im.base <= rcx < self.im.base + len(self.im.img):
            self.ctor_outs.add(rcx)

    def _on_special(self, uc, addr, size, data):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        kind = self.special[addr]
        # header marks "being built" (-1); footer stores an epoch <= the thread epoch (INT_MIN), i.e. done
        uc.mem_write(rcx, struct.pack("<i", -1 if kind == "init_header" else -0x80000000))
        self._ret(0)

    def _on_stub(self, uc, addr, size, data):
        if addr not in self.imports:
            return super()._on_stub(uc, addr, size, data)
        name = self.imports[addr].split("!", 1)[1]
        rcx, rdx, r8, r9 = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        if name == "?Set@CUtlString@@QEAAXPEBD@Z":
            self._set_string(rcx, rdx)
            return self._ret(rcx)
        if name == "?Format@CUtlString@@QEAAHPEBDZZ":
            s = self._format(self.cstr(rdx) or "", [r8, r9] + [self._arg(k) for k in range(5, 12)])
            p = self.alloc(len(s.encode()) + 1)
            uc.mem_write(p, s.encode() + b"\0")
            uc.mem_write(rcx, struct.pack("<Q", p))
            return self._ret(len(s))
        if name == "UtlVectorMemory_CalcNewAllocationCount":
            return self._ret(max(r8, rcx + 1, 4))
        if name == "UtlVectorMemory_Alloc":
            # (old mem, bool owned-and-fresh, new bytes, old bytes)
            p = self.alloc(max(r8, 8))
            if rcx and r9:
                uc.mem_write(p, bytes(uc.mem_read(rcx, r9)))
            return self._ret(p)
        if name.startswith("??0CUtlString") or name.startswith("??1CUtlString"):
            if name.startswith("??0") and rdx and "PEBD" in name:
                self._set_string(rcx, rdx)
            elif name.startswith("??0"):
                uc.mem_write(rcx, struct.pack("<Q", 0))
            return self._ret(rcx)
        if name == "?Get@CUtlString@@QEBAPEBDXZ":
            v = struct.unpack("<Q", uc.mem_read(rcx, 8))[0]
            return self._ret(v or self.empty())
        self.missing[name] = self.missing.get(name, 0) + 1
        return self._ret(0)

    def empty(self):
        if not hasattr(self, "_empty"):
            self._empty = self.alloc(8)
        return self._empty

    def run(self, fn, rcx, rdx):
        return self.call(fn, rcx=rcx, rdx=rdx)


DESC_CTOR = 0x1807511e0
DESC_COPY = 0x1805ce5c0   # descriptor copy into the getter's static (rcx = the static)


def _vec(rec, raw, off, elem, name_at):
    n = struct.unpack_from("<i", raw, off)[0]
    mem = struct.unpack_from("<Q", raw, off + 8)[0]
    if not (0 < n < 500 and mem):
        return []
    return [rec.cstr(struct.unpack("<Q", rec.u.mem_read(mem + elem * k + name_at, 8))[0], 200) for k in range(n)]


def read_descriptor(rec, addr):
    """A type descriptor's fields (docs/re/MODELDOC.md §3.2; reader / writer addresses there)."""
    raw = bytes(rec.u.mem_read(addr, TYPE_INFO_SIZE))
    q = lambda o: struct.unpack_from("<Q", raw, o)[0]
    i = lambda o: struct.unpack_from("<i", raw, o)[0]
    s = lambda o: rec.cstr(q(o), 400) if q(o) else None
    return {
        "raw": raw.hex(), "name": s(0x8), "base": s(0x18), "root": raw[0x38], "factory": hex(q(0x40)),
        "scope": i(0x48), "features": struct.unpack_from("<I", raw, 0x4c)[0],
        "description": s(0x50), "category": s(0x58), "category_icon": s(0x60), "add": s(0x68), "add_dialog": s(0x70),
        "replace_tags": _vec(rec, raw, 0x78, 8, 0), "name_rule": i(0x90),
        "hidden": raw[0x94], "icon_tint": raw[0x95], "icon_recolor": raw[0x96], "any_child": raw[0x97],
        "bone_context": raw[0x98], "viewport_flag": raw[0x99],
        "parents": _vec(rec, raw, 0xa0, 16, 8), "auto_parents": _vec(rec, raw, 0xb8, 16, 8),
        "removed_parents": _vec(rec, raw, 0xd0, 16, 8),
        "icon": s(0xe8), "dynamic_icon": q(0x128) != 0, "doc_kinds": list(raw[0x130:0x134]), "kind": i(0x134),
    }


REGISTRY_HEAD = 0x1819552a0   # the registry list head the .CRT$XCU stubs push onto
CRT_PROBE = 0x180ffcc38       # an entry inside the .CRT$XCU initializer table


def registry_getters(img, base):
    """The node registry's getters in registry order (docs/re/MODELDOC.md §3.2): each of the 425 .CRT$XCU
    static-init stubs pushes {getter, next} at the head of DAT_1819552a0 (e.g. stub 0x180012c00), so the list runs
    in reverse table order; FUN_1805e1930 walks it from the head."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    q = lambda a: struct.unpack_from("<Q", img, a - base)[0]
    rip = lambda i: i.address + i.size + int(i.op_str.split("rip + ")[1].rstrip("]"), 16)

    def stub_node(a):
        ins = list(md.disasm(bytes(img[a - base: a - base + 0x20]), a))
        if len(ins) < 5 or ins[3].mnemonic != "mov":
            return None
        try:
            return rip(ins[2]) if rip(ins[0]) == REGISTRY_HEAD else None
        except (IndexError, ValueError):
            return None

    code = lambda p: base + 0x1000 <= p < base + 0xfc0000
    lo = hi = CRT_PROBE
    while code(q(lo - 8)):
        lo -= 8
    while code(q(hi + 8)):
        hi += 8
    out = [q(node) for node in (stub_node(q(a)) for a in range(lo, hi + 8, 8)) if node]
    return out[::-1]


def getter_fns(im, path):
    """Start addresses (.pdata) of every function with an E8 call to DESC_CTOR."""
    import bisect, pefile
    pe = pefile.PE(path, fast_load=True)
    pe.parse_data_directories([3])
    b = pe.OPTIONAL_HEADER.ImageBase
    fs = sorted((b + e.struct.BeginAddress, b + e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION)
    starts = [f[0] for f in fs]
    img, out = im.img, set()
    for i in range(len(img) - 5):
        if img[i] == 0xE8 and im.base + i + 5 + struct.unpack_from("<i", img, i + 1)[0] == DESC_CTOR:
            k = bisect.bisect_right(starts, im.base + i) - 1
            if k >= 0 and fs[k][0] <= im.base + i < fs[k][1]:
                out.add(fs[k][0])
    return sorted(out)


def attr_record(im, rec, p):
    """One attribute object as JSON: vtable, RTTI, the strings the property editor reads, and the raw 0x300 bytes."""
    raw = bytes(rec.u.mem_read(p, ATTR_DUMP))
    q = lambda o: struct.unpack_from("<Q", raw, o)[0]
    vtab = q(0)
    col = im.q(vtab - 8) if im.ok(vtab - 8) else 0
    tname, bases = None, []
    if col and im.ok(col):
        td = im.base + struct.unpack_from("<I", im.img, col - im.base + 12)[0]
        tname = im.s(td + 16)
        # class hierarchy: COL+0x10 -> CHD {sig, attrs, nBases, base array RVA}; base[1] is the
        # CConcreteToolAttr*<T, Owner> template the local CAttr_<member> struct derives from
        chd = im.base + struct.unpack_from("<I", im.img, col - im.base + 16)[0]
        nb, arr = struct.unpack_from("<II", im.img, chd - im.base + 8)
        bases = []
        for k in range(nb):
            bcd = im.base + struct.unpack_from("<I", im.img, im.base + arr - im.base + 4 * k)[0]
            btd = im.base + struct.unpack_from("<I", im.img, bcd - im.base)[0]
            bases.append(im.s(btd + 16))
    return {
        "vtable": hex(vtab), "local": tname, "bases": bases[1:],
        "key": rec.cstr(q(8)), "owner": rec.cstr(q(0x10)), "lib": rec.cstr(q(0x18)),
        "help": rec.cstr(q(0x20)), "display": rec.cstr(q(0x38)),
        # +0x30 group (slot 21), +0x40 description (slot 24), +0x48 edit-kind argument (slot 7), +0x78 icon
        # (slot 41); docs/re/MODELDOC_PROPERTIES.md §0
        "group": rec.cstr(q(0x30)) if q(0x30) else None, "description": rec.cstr(q(0x40)) if q(0x40) else None,
        "arg": rec.cstr(q(0x48)) if q(0x48) else None, "icon": rec.cstr(q(0x78)) if q(0x78) else None,
        "raw": raw.hex(),
    }


def rtti_types(inv):
    """vtable address -> RTTI class name, and class -> (primary vtable, bases)."""
    by_vt, classes = {}, {}
    for name, v in inv["rtti"].items():
        for t in v["vtables"]:
            by_vt[int(t["addr"], 16)] = name
        prim = [t for t in v["vtables"] if t["objoff"] == 0]
        classes[name] = (int(prim[0]["addr"], 16) if prim else None, v["bases"], v["mangled"])
    return by_vt, classes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default="binaries/modeldoc_editor_20261124.dll")
    ap.add_argument("--inv", default="out/inv_modeldoc_editor.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--only")
    a = ap.parse_args()
    im = Image(a.dll)
    inv = json.load(open(a.inv))
    by_vt, classes = rtti_types(inv)
    nodes = sorted(k for k, v in classes.items() if k == "CModelDocNode" or "CModelDocNode" in v[1])
    if a.only:
        nodes = [n for n in nodes if n in a.only.split(",")]
    out = {"dll": a.dll, "slot": SLOT_BUILD_ATTRS, "classes": {}}
    attrs = {}
    rec = AttrRecorder(im, 0x180bf5d90, 0x180bf5d24)
    for n_ in nodes:
        n = n_
        vt = classes[n][0]
        fn = im.q(vt + 8 * SLOT_BUILD_ATTRS)
        lst = rec.alloc(0x20)
        err = rec.run(fn, 0, lst)
        size = struct.unpack("<i", rec.u.mem_read(lst, 4))[0]
        mem = struct.unpack("<Q", rec.u.mem_read(lst + 8, 8))[0]
        ptrs = [struct.unpack("<Q", rec.u.mem_read(mem + 8 * k, 8))[0] for k in range(max(size, 0))] if mem else []
        out["classes"][n] = {"vtable": hex(vt), "build_attrs": hex(fn), "bases": classes[n][1],
                             "attrs": [hex(p) for p in ptrs], **({"error": err} if err else {})}
        for p in ptrs:
            if hex(p) in attrs:
                continue
            attrs[hex(p)] = attr_record(im, rec, p)
        # slot 31: the class's static type descriptor (CModelDocRenderMeshFile 0x18061ce10 -> 0x18061e8a0,
        # built once behind a guard; 0x1818efda0). Dumped raw with every string pointer resolved.
        tfn = im.q(vt + 8 * SLOT_TYPE_INFO)
        terr = rec.run(tfn, 0, 0)
        tp = rec.u.reg_read(UC_X86_REG_RAX)
        info = {"fn": hex(tfn), "addr": hex(tp)}
        if terr:
            info["error"] = terr
        else:
            info.update(read_descriptor(rec, tp))
        out["classes"][n_]["type_info"] = info
    out["attrs"] = attrs
    # abstract base descriptors (RenderMeshFileBase …) have no class of their own: they are the statics the
    # descriptor ctor FUN_1807511e0 was called on directly (concrete classes build theirs on the stack and copy
    # it with FUN_1805ce5c0)
    # Base descriptors are found by name at run time (+0x20 stays null in the statics), so run every getter that
    # builds one: each function that calls the descriptor ctor (callers.py 0x1807511e0), with no arguments
    getter_of = {}   # static descriptor -> the getter that returns it (the function the registry stubs push)
    for fn in getter_fns(im, a.dll):
        if not rec.run(fn, 0, 0):
            getter_of.setdefault(rec.u.reg_read(UC_X86_REG_RAX), fn)
    seen = {c["type_info"]["addr"] for c in out["classes"].values()}
    out["base_descriptors"] = {hex(d): read_descriptor(rec, d) for d in sorted(rec.ctor_outs) if hex(d) not in seen}
    # registry getters that build their descriptor without a direct ctor call (inlined): run them too
    for fn in registry_getters(im.img, im.base):
        if fn not in getter_of.values() and not rec.run(fn, 0, 0):
            getter_of.setdefault(rec.u.reg_read(UC_X86_REG_RAX), fn)
    for d, info in out["base_descriptors"].items():
        if int(d, 16) in getter_of:
            info["fn"] = hex(getter_of[int(d, 16)])
    # and every descriptor reached through a +0x20 base pointer (GameDataNode, AnimMarkupBase …: built by the
    # derived getter's call into the base getter, sometimes inlined, so not always through a ctor call we saw)
    todo = [c["type_info"] for c in out["classes"].values() if "raw" in c["type_info"]] + list(out["base_descriptors"].values())
    while todo:
        bp = struct.unpack_from("<Q", bytes.fromhex(todo.pop()["raw"]), 0x20)[0]
        if bp and hex(bp) not in seen and hex(bp) not in out["base_descriptors"]:
            d = read_descriptor(rec, bp)
            out["base_descriptors"][hex(bp)] = d
            todo.append(d)
    out["unhandled_imports"] = rec.missing
    json.dump(out, open(a.out, "w"), indent=1)
    errs = sum(1 for c in out["classes"].values() if "error" in c)
    print("%d classes (%d errors), %d attrs, unhandled imports %s" % (len(nodes), errs, len(attrs), rec.missing))


if __name__ == "__main__":
    main()

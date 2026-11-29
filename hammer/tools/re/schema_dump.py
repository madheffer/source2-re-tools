"""schema_dump.py <dll> --out <json> -- a module's schema (classes, fields, enums, metadata), from the PE.

Source 2 modules carry their schema as static binding records that InstallSchemaBindings hands to
schemasystem.dll (registrar list at a .data pointer, walked in 4 phases; particles.dll 20261124:
InstallSchemaBindings 0x180429a60 -> 0x1804298e0). Each class's GetSchemaBinding virtual is a thunk
`lea rdx, <record>; call <helper>` (particles: helper 0x18040f900, 741 callers), which is how the
records are found here.

Class record (0x70 bytes):
  +0x08 name  +0x10 module (runtime)  +0x20 i32 size, i16 nFields, i16 nStaticMetadata
  +0x28 u8 align (0xff = computed), u8 nBases, i16 MI depth, i16 SI depth
  +0x30 fields  +0x38 bases {i32 offset, rec*} (0x10 each)  +0x40 field metadata overrides
  +0x48 static metadata  +0x50 type scope (runtime)  +0x60 u32 flags  +0x68 setup fn
Field (0x20): name, type (0xf000..00|builtin+3 for primitives, else 0 = set by the setup fn),
  i32 offset, i32 nMetadata, metadata*.
Enum record (0x50): +0x08 name, +0x18 u8 size, u8 align, u16 flags, u16 nEnumerators, u16 nMetadata,
  +0x20 enumerators {name, i64 value, i64 nMetadata, metadata*} (0x20 each), +0x28 metadata.
Metadata entry: {name, value*}.

Setup fn (op in ecx, binding in rdx): op 0 fills each non-primitive field type through the type scope
([rdx+0x50]) into [[rdx+0x30] + 0x20*i + 8]. It is run in unicorn against a recording scope
(schema_types.py), so every compound type comes from the binary's own construction.
"""
import argparse
import json
import struct

import capstone
import pefile

BUILTIN = ["<invalid>", "void", "char", "int8", "uint8", "int16", "uint16", "int32", "uint32",
           "int64", "uint64", "float32", "float64", "bool"]  # schemasystem.dll 0x18004ba80


class Image:
    def __init__(self, path):
        self.pe = pefile.PE(path, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.img = bytes(self.pe.get_memory_mapped_image())

    def ok(self, va):
        return self.base <= va < self.base + len(self.img)

    def q(self, va):
        return struct.unpack_from("<Q", self.img, va - self.base)[0]

    def d(self, va):
        return struct.unpack_from("<I", self.img, va - self.base)[0]

    def i(self, va):
        return struct.unpack_from("<i", self.img, va - self.base)[0]

    def h(self, va):
        return struct.unpack_from("<H", self.img, va - self.base)[0]

    def b(self, va):
        return self.img[va - self.base]

    def s(self, va, n=4096):
        if not va or not self.ok(va):
            return None
        o = va - self.base
        e = self.img.find(b"\0", o, o + n)
        if e < 0:
            return None
        raw = self.img[o:e]
        try:
            t = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return t if all(c >= " " or c in "\t\r\n" for c in t) else None


def binding_records(im):
    """Records named by GetSchemaBinding thunks: lea rdx,[rip+rec] then call helper (same helper for all)."""
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    text = next(s for s in im.pe.sections if s.Name.startswith(b".text"))
    t0 = im.base + text.VirtualAddress
    code = im.img[text.VirtualAddress:text.VirtualAddress + text.Misc_VirtualSize]
    # 48 8d 15 xx xx xx xx (lea rdx,[rip+X]) followed within 8 bytes by e8 (call)
    helpers, recs = {}, {}
    i = code.find(b"\x48\x8d\x15")
    while i != -1:
        tgt = t0 + i + 7 + struct.unpack_from("<i", code, i + 3)[0]
        for j in range(i + 7, i + 15):
            if code[j] == 0xE8:
                call = t0 + j + 5 + struct.unpack_from("<i", code, j + 1)[0]
                if im.ok(tgt) and im.s(im.q(tgt + 8)) and im.q(tgt) == 0:
                    helpers[call] = helpers.get(call, 0) + 1
                    recs.setdefault(call, set()).add(tgt)
                break
        i = code.find(b"\x48\x8d\x15", i + 1)
    helper = max(helpers, key=helpers.get)
    return helper, sorted(recs[helper])


def metadata(im, ptr, n):
    out = []
    for k in range(n):
        e = ptr + 0x10 * k
        name = im.s(im.q(e))
        vp = im.q(e + 8)
        out.append({"name": name, "value": meta_value(im, vp)})
    return out


def meta_value(im, vp):
    """Metadata values point at the value: a char* for string-valued keys, an int/float for numeric
    ones, a function for MGetKV3ClassDefaults-style keys. Kept raw where the kind is unknown."""
    if not vp:
        return None
    if not im.ok(vp):
        return {"ptr": hex(vp)}
    p = im.q(vp)
    s = im.s(p) if im.ok(p) else None
    if s is not None:
        return s
    return {"ptr": hex(vp), "q": hex(p), "i32": im.i(vp), "f32": struct.unpack("<f", struct.pack("<I", im.d(vp)))[0]}


def prim(t):
    if t >> 60 == 0xF:
        k = (t & 0xFFFF) - 3
        return BUILTIN[k] if 0 <= k < len(BUILTIN) else "builtin?%d" % k
    return None


def read_class(im, rec):
    c = {"rec": hex(rec), "name": im.s(im.q(rec + 8)), "size": im.i(rec + 0x20),
         "align": im.b(rec + 0x28), "flags": hex(im.d(rec + 0x60)), "setup": hex(im.q(rec + 0x68))}
    nf, nsm, nb = im.h(rec + 0x24), im.h(rec + 0x26), im.b(rec + 0x29)
    fp, bp, smp = im.q(rec + 0x30), im.q(rec + 0x38), im.q(rec + 0x48)
    c["bases"] = [{"offset": im.i(bp + 0x10 * k), "rec": hex(im.q(bp + 0x10 * k + 8)),
                   "name": im.s(im.q(im.q(bp + 0x10 * k + 8) + 8))} for k in range(nb)] if bp else []
    c["metadata"] = metadata(im, smp, nsm) if smp else []
    fields = []
    for k in range(nf):
        f = fp + 0x20 * k
        t = im.q(f + 8)
        fields.append({"name": im.s(im.q(f)), "type": prim(t), "offset": im.i(f + 0x10),
                       "metadata": metadata(im, im.q(f + 0x18), im.i(f + 0x14)) if im.q(f + 0x18) else []})
    c["fields"] = fields
    return c


def read_enum(im, rec):
    sz, al, fl, n, nm = im.b(rec + 0x18), im.b(rec + 0x19), im.h(rec + 0x1A), im.h(rec + 0x1C), im.h(rec + 0x1E)
    ep, mp = im.q(rec + 0x20), im.q(rec + 0x28)
    items = []
    for k in range(n):
        e = ep + 0x20 * k
        v = struct.unpack_from("<q", im.img, e + 8 - im.base)[0]
        items.append({"name": im.s(im.q(e)), "value": v,
                      "metadata": metadata(im, im.q(e + 0x18), im.i(e + 0x10)) if im.q(e + 0x18) else []})
    return {"rec": hex(rec), "name": im.s(im.q(rec + 8)), "size": sz, "align": al, "flags": fl,
            "items": items, "metadata": metadata(im, mp, nm) if mp else []}


def is_enum(im, rec):
    sz, n, ep = im.b(rec + 0x18), im.h(rec + 0x1C), im.q(rec + 0x20)
    return sz in (1, 2, 4, 8) and n > 0 and im.ok(ep) and bool(im.s(im.q(ep))) and im.d(rec + 0x20 + 4) != 0


def enum_records(im, class_recs):
    """Enum records sit in the same .data block as the class records; walk it by shape."""
    cs = set(class_recs)
    lo, hi = min(cs), max(cs) + 0x70
    out, at = [], lo - 0x4000
    while at < hi + 0x4000:
        if at in cs:
            at += 0x70
            continue
        if im.q(at) == 0 and im.s(im.q(at + 8)) and is_enum(im, at):
            out.append(at)
            at += 0x50
            continue
        at += 8
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dll")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-types", action="store_true", help="skip emulating the setup fns")
    a = ap.parse_args()
    im = Image(a.dll)
    import schema_types
    libs = []
    for reg in schema_types.find_registration(im):
        classes = [read_class(im, r) for r in schema_types.table(im, reg["class_table"])]
        enums = [read_enum(im, r) for r in schema_types.table(im, reg["enum_table"])]
        lib = {"lib": reg["name"].replace("CSchemaRegistration_", ""),
               "registration": {k: (hex(v) if isinstance(v, int) else v) for k, v in reg.items()},
               "classes": classes, "enums": enums}
        if not a.no_types:
            common, err = schema_types.fill(im, reg, classes)
            lib["common_types"] = {hex(k): v for k, v in sorted(common.items())}
            if err:
                lib["common_error"] = err
        libs.append(lib)
    out = {"dll": a.dll.replace("\\", "/"), "libs": libs}
    if not a.no_types:
        import schema_defaults
        ser, ok, n = schema_defaults.fill(im, libs)
        out["defaults"] = {"serializer": ser, "classes": n, "decoded": ok}
    json.dump(out, open(a.out, "w"), indent=1)
    print(a.out, ", ".join("%s: %d classes %d enums" % (l["lib"], len(l["classes"]), len(l["enums"])) for l in libs))


if __name__ == "__main__":
    main()

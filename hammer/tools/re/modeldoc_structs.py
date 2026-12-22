"""modeldoc_structs.py [--attrs out/modeldoc_attrs.json] [--enums out/modeldoc_enums.json] --out out/modeldoc_structs.json
-- the struct attribute tables and array elements the ModelDoc property editor shows (re2_props §6, ENTITIES.md §5.3).

Structs. A struct value's rows are its table's attributes: CDefaultToolAttrTableForStruct<T> (one per struct type,
RTTI) slot 0 (this, ctx, out) appends the struct's static attribute objects to a CUtlVector<IToolAttr*> (e.g.
CModelDocAdditionalAnimFile 0x18062c2f0 -> 0x1806342d0), built the way node classes build theirs (modeldoc_attrs.py).
Every member is dumped with modeldoc_attrs.attr_record, so modeldoc_nodes.py reads it like a node attribute.
Kind-3 members get their choice list through modeldoc_enums.choices (value slot 9 -> iface slot 2).

Array elements. An array attribute's slot 10 (vf 0x50) is its array interface (attr+0x2f8; CUtlVector<T> attrs share the
base layout: +0x48 element-default callback, +0x68 resizable = 1 for every ModelDoc array). Interface slot 2 (vf 0x10)
Insert(ctx, index) puts a new element in: CUtlString vectors 0x18066fcf0 write "" (callback +0x48 null), struct vectors
default-construct T (CModelDocAdditionalAnimFile 0x1806300c0: {0, ""}). Here the insert runs on a fresh factory node
of the last registry class that lists the attribute (as the capture FUN_180752050 picks it), then slot 1 (vf 8,
0x18062fd90) gives the element's own attribute (CArrayElementAccess, built per index), whose vf35 capture (+0x118)
stores the element value in its default slot; modeldoc_defaults.decode reads it (structs through their sub-attributes).

Rules read from the decompile (no emulated source):
- SUPPRESS: a member's slot 18 IsSuppressed callback (+0x110) run on the struct object.
- FLATTEN: KV3 metadata the struct builders set (FUN_180b02c50 bool / FUN_180b02d50 number at attr+0x60); the only
  writers of the propattr_* names in this dll are the functions named below (string xrefs).

Member defaults ("default" of a struct member's record): the static default its IsDefault (vf33) and Reset (vf34) use,
as the registration leaves it.

Output: {"structs": {T: {"table", "build", "attrs": [ptr]}}, "attrs": {ptr: record}, "enums": {ptr: modeldoc_enums
entry}, "elements": {"<owner>.<key>": value}, "rules": {"<struct>.<key>": {...}}}.
"""
import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import modeldoc_attrs as M  # noqa: E402
import modeldoc_defaults as D  # noqa: E402
import modeldoc_enums as E  # noqa: E402
from schema_dump import Image  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RAX  # noqa: E402

RULES = {
    # slot 18 0x1807b7ca0 calls +0x110 = 0x1807b87a0 (struct+8 == 0); +8 is copy_and_simplify (getter 0x180794a70)
    "CModelDocLODMeshReference.simplify_params": {"suppressUnless": "copy_and_simplify", "fn": "0x1807b87a0"},
    # FUN_1807b43d0 (CModelDocLODMeshReference table): mesh_name flatten_into_parent_row + flatten_stretch_factor 1;
    # copy_and_simplify flatten_into_parent_row + flatten_include_label
    "CModelDocLODMeshReference.mesh_name": {"flatten": True, "stretch": 1, "fn": "0x1807b43d0"},
    "CModelDocLODMeshReference.copy_and_simplify": {"flatten": True, "includeLabel": True, "fn": "0x1807b43d0"},
    # FUN_1807b5b10 (CModelDocLODGroupBase list): mesh_references propattr_stretch_editor_into_label_column
    "CModelDocLODGroupBase.mesh_references": {"stretchIntoLabel": True, "fn": "0x1807b5b10"},
}
SUPPRESS_CB = {0x1807b87a0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default=os.path.join(paths.BINARIES, "modeldoc_editor_20261124.dll"))
    ap.add_argument("--inv", default=os.path.join(paths.OUT, "inv_modeldoc_editor.json"))
    ap.add_argument("--attrs", default=os.path.join(paths.OUT, "modeldoc_attrs.json"))
    ap.add_argument("--enums", default=os.path.join(paths.OUT, "modeldoc_enums.json"))
    ap.add_argument("--out", default=os.path.join(paths.OUT, "modeldoc_structs.json"))
    a = ap.parse_args()
    D.CAT.update(json.load(open(a.attrs)))
    if os.path.exists(a.enums):
        D.ENUMS.update(json.load(open(a.enums)))
    inv = json.load(open(a.inv))
    im = Image(a.dll)
    rec = D.Rec(im, 0x180bf5d90, 0x180bf5d24)
    D.G["im"] = im
    u = rec.u
    q = lambda x: struct.unpack("<Q", u.mem_read(x, 8))[0]
    i32 = lambda x: struct.unpack("<i", u.mem_read(x, 4))[0]
    f32 = lambda x: struct.unpack("<f", u.mem_read(x, 4))[0]
    u.mem_write(D.INIT_MODELDOC_LIB, b"\x01")
    order, desc_of, _ = D.registry_order(im, rec, q)
    lists = {}
    for c in D.CAT["classes"].values():
        lst = rec.alloc(0x20)
        rec.run(int(c["build_attrs"], 16), 0, lst)
        n, mem = i32(lst), q(lst + 8)
        lists[c["type_info"].get("name")] = [q(mem + 8 * k) for k in range(n)] if mem and n > 0 else []
    last_class = {}
    for n in order:
        if q(desc_of[n] + 0x40) == 0:
            continue
        rec.run(D.CAPTURE, desc_of[n], 0)
        for p in lists.get(n, []):
            last_class[p] = n
    D.G.update(rec=rec, q=q, i32=i32, f32=f32, last_class=last_class, desc_of=desc_of)

    out = {"structs": {}, "attrs": {}, "enums": {}, "elements": {}, "elementAttrs": {}, "rules": RULES}
    # struct tables
    for k, v in inv["rtti"].items():
        if not k.startswith("?$CDefaultToolAttrTableForStruct@"):
            continue
        name = k.split("@")[1][1:]
        vt = int(v["vtables"][0]["addr"], 16)
        lst = rec.alloc(0x20)
        err = rec.call(im.q(vt), 0, rec.alloc(0x28), lst)
        n, mem = i32(lst), q(lst + 8)
        ptrs = [q(mem + 8 * j) for j in range(n)] if mem and n > 0 else []
        out["structs"][name] = {"table": hex(vt), "build": hex(im.q(vt)), "attrs": [hex(p) for p in ptrs],
                                **({"error": err} if err else {})}
        for p in ptrs:
            r = M.attr_record(im, rec, p)
            cb = q(p + 0x110)
            if cb:
                r["suppressCb"] = hex(cb)
                if cb not in SUPPRESS_CB:
                    print("unknown slot 18 callback", r["owner"], r["key"], hex(cb))
            out["attrs"][hex(p)] = r
    # their choice lists
    E.patch_stubs()
    for ad, r in out["attrs"].items():
        if struct.unpack_from("<i", bytes.fromhex(r["raw"]), 0x28)[0] != 3:
            continue
        gc, arr, items = E.choices(rec, int(ad, 16), False)
        if not items:
            gc, arr, items = E.choices(rec, int(ad, 16), True)
        out["enums"][ad] = {"owner": r["owner"], "key": r["key"], "display": r["display"], "getchoices": gc,
                            "array": arr, "items": items}
    D.ENUMS.update(out["enums"])
    # their defaults (vf33 IsDefault / vf34 Reset), read before any insert below captures again. The member attributes are
    # one static object per struct type; the only writer besides their constructor is the registration's capture
    # (FUN_180752050 -> a struct attribute's vf35 -> FUN_180b028f0 over its members), so the last registered class with
    # an attribute of that struct type sets them (CModelDocTransformStruct: CModelDocEditorCamera.transform).
    for s in out["structs"].values():
        for ptr in s["attrs"]:
            p, r = int(ptr, 16), out["attrs"][ptr]
            sv = {"bases": D.rtti_bases(im, q(p))[1:], "owner": r["owner"]}
            kind, t = D.vtype(sv)
            # a struct member has no default of its own: IsDefault and Reset go to its members (FUN_180b01ed0, FUN_180b02ad0)
            d = D.decode(rec, q, i32, f32, p, kind, t, ptr if t.startswith("enum:") else None)
            if d is not None and not isinstance(d, dict):
                r["default"] = d
    def member_arrays(sp, ctx):
        """The struct value of attribute `sp` (vf11 +0x58: {type, name, hash, value, provider}, laid out as a
        context) and a new element of each of its member arrays."""
        var = rec.alloc(0x28)
        if rec.call(q(q(sp) + 0x58), sp, var, ctx):
            return
        prov = q(var + 0x20)
        if not prov:
            return
        lst = rec.alloc(0x18); buf = rec.alloc(0x200)
        u.mem_write(lst, struct.pack("<iiQiI", 0, 0, buf, 0x20, 0x80000000))
        if rec.call(q(q(prov)), prov, var, lst):
            return
        for k in range(i32(lst)):
            m = q(q(lst + 8) + 8 * k)
            mb = D.rtti_bases(im, q(m))
            if len(mb) > 1 and "CUtlVector" in mb[1]:
                mid = (rec.cstr(q(m + 0x10)) or "") + "." + rec.cstr(q(m + 8))
                if mid not in out["elements"]:
                    new_element(m, var, mid, True)

    def new_element(p, ctx, aid, nested=False):
        """Array iface (attr vf 0x50) slot 2 Insert(ctx, 0), slot 1 the element attribute, its vf35 capture."""
        rec.call(q(q(p) + 0x50), p)
        arr = u.reg_read(UC_X86_REG_RAX)
        errs = [rec.call(q(q(arr) + 0x10), arr, ctx, 0)]
        errs.append(rec.call(q(q(arr) + 8), arr, ctx, 0))
        el = u.reg_read(UC_X86_REG_RAX)
        errs.append(rec.call(q(q(el) + 0x118), el, ctx))
        if any(errs):
            out["elements"][aid] = {"_error": [e for e in errs if e]}
            return
        # the element attribute's own property-editor fields (CArrayElementAccess: +0x28 edit kind, +0x38 display,
        # +0x48 argument, +0x50 auto-expand, +0x54 suppressed, +0x55 hidden)
        b = bytes(u.mem_read(el, 0x60))
        out["elementAttrs"][aid] = {"vtable": hex(q(el)), "edit": struct.unpack_from("<i", b, 0x28)[0],
                                    "display": rec.cstr(q(el + 0x38)) if q(el + 0x38) else None,
                                    "arg": rec.cstr(q(el + 0x48)) if q(el + 0x48) else None,
                                    "expand": b[0x50], "suppressed": b[0x54], "hidden": b[0x55],
                                    # slot 19 (vf 0x98) display callbacks before +0x38: +0x150 / +0x140 (scalar
                                    # templates, 0x1801949f0) or +0x1a0 / +0x190 (struct templates, 0x1807b1a50)
                                    "displayCb": [hex(q(el + o)) for o in (0x140, 0x150, 0x190, 0x1a0)]}
        sv = {"bases": D.rtti_bases(im, q(el))[1:], "owner": rec.cstr(q(el + 0x10)) or ""}
        kind, t = D.vtype(sv)
        if nested:
            D.G["ctx_once"] = ctx
        # an enum element decodes through the array attribute's choice list (array slot 5 GetChoices)
        out["elements"][aid] = D.decode(rec, q, i32, f32, el, kind, t, hex(p) if t.startswith("enum:") else None)
        D.G.pop("ctx_once", None)
        if "CUtlVector" in t:
            new_element(el, ctx, aid + "[]", nested)  # an array of arrays: the inner element
        elif isinstance(out["elements"][aid], dict):
            member_arrays(el, ctx)

    # a new element of every array attribute
    for ad, v in D.CAT["attrs"].items():
        if "CUtlVector" not in v["bases"][0]:
            continue
        p = int(ad, 16)
        cls = last_class.get(p) or next((n for n, ps in lists.items() if p in ps and n in desc_of
                                         and q(desc_of[n] + 0x40)), None)
        aid = v["owner"] + "." + v["key"]
        if not cls:
            out["elements"][aid] = {"_error": "no factory class lists it"}
            continue
        node, ctx = D.node_ctx(cls)
        D.G["cls_override"] = cls
        new_element(p, ctx, aid)
        D.G["cls_override"] = None
        # struct attributes hold member arrays too (CModelDocTestNode.EmbeddedStruct)
    for ad, v in D.CAT["attrs"].items():
        p = int(ad, 16)
        if v["bases"][0].startswith("CConcreteToolAttrGetSet<class CModelDoc") and "CUtlVector" not in v["bases"][0]:
            cls = last_class.get(p)
            if cls:
                node, ctx = D.node_ctx(cls)
                D.G["cls_override"] = cls
                member_arrays(p, ctx)
                D.G["cls_override"] = None
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1)
    bad = [k for k, x in out["elements"].items() if isinstance(x, dict) and "_error" in x]
    print("%d struct tables, %d member attrs, %d member choice lists, %d array elements (%d errors %s)"
          % (len(out["structs"]), len(out["attrs"]), len(out["enums"]), len(out["elements"]), len(bad), bad))


if __name__ == "__main__":
    main()

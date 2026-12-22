"""modeldoc_nodes.py [attrs.json] [--out docs/data/modeldoc_nodes.json] -- ModelDoc's node catalog.

Input: modeldoc_attrs.py's output for modeldoc_editor.dll (out/modeldoc_attrs.json). Output: what the browser
ModelDoc editor needs to build, read and write node trees (docs/re/MODELDOC.md §3), compacted:

  {"source", "format": {"name", "guid"},
   "classes": {KV3 _class name: {"cpp", "base" (KV3 name of the base descriptor), "abstract", "description",
                "category", "categoryIcon", "icon", "parents" [KV3 names], "attrs" [attr ids in list order],
                "addAttrs" [[name, atom type]] (node vf 0x260, the node menu's Add Attribute list),
                "refKind" (node vf 0x140: the edit kind of the attributes that name such a node; absent = -1),
                "flags" (type descriptor +0x48), "descriptor" (address)}},
   "attrs": {attr id "<owner cpp>.<key>": {"key", "display", "owner", "type" (C++), "kind"}}}

* A class's "attrs" is its slot-7 attribute list as the dll builds it: the base class's list first (the builder
  calls its base's builder before appending its own), so it is the order the editor shows and saves.
* "kind" is the C++ value type read as the editor and the file see it: bool, int, uint, float, string, vec2,
  vec3, angle (QAngle), euler (DegreeEuler), color, curve (CPiecewiseCurve), enum:<C++ enum>, array:<kind or
  C++ element>.
* "format" is the KV3 format the dll saves (name pointer 0x181054130 -> "modeldoc41", the 16 GUID bytes after it).
* Abstract descriptors (factory +0x40 null) are kept: they name the base of concrete classes.
"""
import argparse
import ctypes
import json
import os
import struct
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import keybindings
from modeldoc_attrs import registry_getters  # noqa: E402

FORMAT_NAME_PTR = 0x181054130
# The feature bits gameinfo.gi's ModelDoc/features gives CS2 ("cs2;modelconfig;animgraph;animgraph_compatibility_force;
# editorconfig;gamepreview", parsed by InitModelDocLib FUN_1805e14b0): a class whose +0x4c bits are set and miss
# this mask is dropped from the registry (FUN_1807521c0 in FUN_1805e1930).
CS2_FEATURES = 0x40EB

KINDS = {
    "bool": "bool", "int": "int", "unsigned int": "uint", "float": "float",
    "class CUtlString": "string", "class Vec2D<float>": "vec2", "class Vec3D<float>": "vec3",
    "class QAngle": "angle", "class DegreeEuler": "euler", "class Color": "color", "class CPiecewiseCurve": "curve",
}


def undecorate(mangled):
    """MSVC type name (.?AV...) to C++ text through dbghelp (UNDNAME_TYPE_ONLY | NO_ARGUMENTS)."""
    dbg = ctypes.WinDLL("dbghelp")
    buf = ctypes.create_string_buffer(4096)
    dbg.UnDecorateSymbolName(mangled[1:].encode(), buf, 4096, 0x2800)
    return buf.value.decode()


def split_args(s):
    """The top-level template arguments of 'X<a,b<c,d>,e>'."""
    body = s[s.index("<") + 1: s.rindex(">")]
    out, depth, cur = [], 0, ""
    for ch in body:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return out


def kind_of(t):
    if t in KINDS:
        return KINDS[t]
    if t.startswith("enum "):
        return "enum:" + t[5:]
    if t.startswith("class CUtlVector<"):
        el = split_args(t)[0]
        k = kind_of(el)
        return "array:" + k
    return t.replace("class ", "").replace("struct ", "")


def value_type(attr):
    """C++ value type from the attribute's template bases: CBaseConcreteToolAttrValue<T, Owner>, or for
    CConcreteToolAttrGetForModify<T, Owner> (no Value base) its first argument."""
    for b in attr["bases"]:
        if "CBaseConcreteToolAttrValue" in b or "CConcreteToolAttrGetForModify" in b:
            return split_args(undecorate(b))[0]
    return None


def registry_order(img, base, getter_names):
    """The registry's descriptor names in order. A class's slot 31 is often a jmp thunk (0x18091a6f0: jmp
    0x18091adb0) to the getter the stub registers."""
    names = {}
    for fn, nm in getter_names.items():
        names[fn] = nm
        if img[fn - base] == 0xE9:
            names[fn + 5 + struct.unpack_from("<i", img, fn - base + 1)[0]] = nm
    return [names.get(g, "?%x" % g) for g in registry_getters(img, base)]


def ui_fields(v):
    """The property editor's fields of a tool attribute (docs/re/MODELDOC_PROPERTIES.md §0), non-default ones only:
    +0x28 edit kind (slot 6), +0x30 group, +0x40 description, +0x48 edit argument, +0x50 auto-expand (== 1),
    +0x54 suppressed, +0x55 hidden, +0x58 sort priority, +0x5c required, +0x78 icon, +0x80 flags."""
    raw = bytes.fromhex(v["raw"])
    i32 = lambda o: struct.unpack_from("<i", raw, o)[0]
    out = {"edit": i32(0x28), "group": v.get("group"), "description": v.get("description"), "editArg": v.get("arg"),
           "expand": i32(0x50) == 1, "suppressed": raw[0x54] != 0, "hidden": raw[0x55] != 0, "sort": i32(0x58),
           "required": raw[0x5c] != 0, "icon": v.get("icon"), "flags": i32(0x80)}
    return {k: x for k, x in out.items() if x not in (None, False, 0, "")}


def _lea_rcx(img, base, fn):
    """The displacement of a getter `lea rax, [rcx +/- d]; ret` (an optional leading `xor edx, edx` skipped), else None."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    ins = list(md.disasm(bytes(img[fn - base: fn - base + 16]), fn))
    if len(ins) > 1 and ins[0].mnemonic == "xor" and ins[1].mnemonic == "lea":
        ins = ins[1:]
    if not ins or ins[0].mnemonic != "lea" or "rcx" not in ins[0].op_str:
        return None
    d = ins[0].op_str.split("[")[1].rstrip("]").replace(" ", "")
    return int(d[4:], 16) if d[3] == "+" else -int(d[4:], 16)


def slider_range(img, base, raw, kind):
    """Edit kind 1's range (re2_props §1; base GetPropertyInfo 0x180b875a0): value slot 9 (vf 0x48) gives the value
    interface; for value types 3..7 its slot 4 (vf 0x20) returns a float {min, max, bool +8, +0xc}, for type 1 its
    slot 3 (vf 0x18) an int one. The getters are `lea rax, [rcx - d]`, so the record lies inside the attribute object
    (the 0x300-byte dump). It lands in info+0x38 min, +0x3c max, +0x40 (+0xc) step, +0x44 (+8) biased
    (ENTITIES.md §5.5). Returns [min, max, step, biased] or None."""
    q = lambda a: struct.unpack_from("<Q", img, a - base)[0]
    vt = struct.unpack_from("<Q", raw, 0)[0]
    o9 = _lea_rcx(img, base, q(vt + 0x48))
    if o9 is None or o9 + 8 > len(raw):
        return None
    ivt = struct.unpack_from("<Q", raw, o9)[0]
    isf = kind in ("float", "vec2", "vec3", "angle", "euler")
    m = _lea_rcx(img, base, q(ivt + (0x20 if isf else 0x18)))
    if m is None:
        return None
    o = o9 + m
    lo, hi, biased, step = struct.unpack_from("<ff?xxxf" if isf else "<ii?xxxi", raw, o)
    if isf:
        lo, hi, step = (float(struct.unpack("<f", struct.pack("<f", x))[0]) for x in (lo, hi, step))
    return [lo, hi, step, biased]


NOP_FN = 0x1800320F0  # _guard_check_icall: an empty virtual (CModelDocNode's own vf 0x260)
ADD_ATTR_SLOT = 0x260


def add_attr_list(img, base, fn, seen=None):
    """Node vf 0x260 (the "Add Attribute" list the node menu FUN_1800df630 asks every node for): each entry is
    FUN_18062f1a0(out) then `lea rcx, [name]; mov [rax], rcx` and `mov dword ptr [rax + 8], type` (AnimFile
    0x180634280). A call to another function than the append helper is the base class's list, run first.
    Returns [[name, atom type], ...] in list order."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    seen = seen or set()
    if fn == NOP_FN or fn in seen:
        return []
    seen.add(fn)
    out, name, append = [], None, None
    for ins in md.disasm(bytes(img[fn - base: fn - base + 0x400]), fn):
        if ins.mnemonic == "ret":
            break
        if ins.mnemonic == "call" and ins.op_str.startswith("0x"):
            tgt = int(ins.op_str, 16)
            if append is None and tgt != NOP_FN and out == [] and name is None:
                # the first call after the base call is the append helper; a base list is a call before any entry
                nxt = list(md.disasm(bytes(img[ins.address + ins.size - base: ins.address + ins.size - base + 16]), ins.address + ins.size))
                if nxt and nxt[0].mnemonic == "lea" and "rcx" in nxt[0].op_str:
                    append = tgt
                else:
                    out += add_attr_list(img, base, tgt, seen)
            continue
        if ins.mnemonic == "lea" and ins.op_str.startswith("rcx, [rip"):
            a = ins.address + ins.size + int(ins.op_str.split("+")[1].rstrip("]"), 16)
            name = bytes(img[a - base: img.index(b"\0", a - base)]).decode()
        elif ins.mnemonic == "mov" and ins.op_str.startswith("dword ptr [rax + 8], ") and name is not None:
            out.append([name, int(ins.op_str.split(", ")[1], 16)])
            name = None
    return out


REF_KIND_SLOT = 0x140


def ref_kind(img, base, fn):
    """Node vf 0x140: the edit kind (+0x28) of the string attributes that name a node of this class (`mov eax, imm32;
    ret`; -1 for none). The rename FUN_18022fba0 rewrites those atoms in every node."""
    if img[fn - base] == 0xB8 and img[fn - base + 5] == 0xC3:
        return struct.unpack_from("<i", img, fn - base + 1)[0]
    raise ValueError("vf 0x140 at %x is not mov eax, imm; ret" % fn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("attrs", nargs="?", default=os.path.join(paths.OUT, "modeldoc_attrs.json"))
    ap.add_argument("--dll", default=os.path.join(paths.BINARIES, "modeldoc_editor_20261124.dll"))
    ap.add_argument("--out", default=os.path.join(paths.REPO, "docs", "data", "modeldoc_nodes.json"))
    # FUN_180752050's capture (modeldoc_defaults.py; its --per-class output beside it)
    ap.add_argument("--defaults", default=os.path.join(paths.OUT, "modeldoc_defaults.json"))
    # the class saves' own keys for a fresh node (modeldoc_extras.py)
    ap.add_argument("--extras", default=os.path.join(paths.OUT, "modeldoc_extras.json"))
    # every kind-3 attribute's choice list (modeldoc_enums.py)
    ap.add_argument("--enums", default=os.path.join(paths.OUT, "modeldoc_enums.json"))
    # struct tables, their members' choice lists and a new element of every array (modeldoc_structs.py)
    ap.add_argument("--structs", default=os.path.join(paths.OUT, "modeldoc_structs.json"))
    a = ap.parse_args()
    enums = json.load(open(a.enums, encoding="utf-8")) if os.path.exists(a.enums) else {}
    # FUN_180752050's capture (the attribute's static default: IsDefault and the load reset), from modeldoc_defaults.py;
    # and each class's own constructor values where they differ from it (--per-class)
    defaults = json.load(open(a.defaults)) if os.path.exists(a.defaults) else {}
    pc = a.defaults.replace(".json", "_per_class.json")
    per_class = json.load(open(pc)) if os.path.exists(pc) else {}
    extras = json.load(open(a.extras)) if os.path.exists(a.extras) else {}
    src = json.load(open(a.attrs))
    import pefile
    pe = pefile.PE(a.dll, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()
    name_va = struct.unpack_from("<Q", img, FORMAT_NAME_PTR - base)[0]
    fmt_name = img[name_va - base: img.index(b"\0", name_va - base)].decode()
    guid = str(uuid.UUID(bytes_le=bytes(img[FORMAT_NAME_PTR - base + 8: FORMAT_NAME_PTR - base + 24])))

    sdata = json.load(open(a.structs)) if os.path.exists(a.structs) else {"structs": {}, "attrs": {}, "enums": {}}
    enums = dict(enums, **sdata.get("enums", {}))

    def make_attr(ptr, v):
        t = value_type(v)
        attr = {"key": v["key"], "display": v["display"], "owner": v["owner"], "type": t, "kind": kind_of(t) if t else None}
        attr.update(ui_fields(v))
        if attr.get("edit") == 1:
            r = slider_range(img, base, bytes.fromhex(v["raw"]), attr["kind"])
            if r:
                attr["range"] = r
        e = enums.get(ptr)
        if e:
            # [value, caption] or [value, caption, description]: the combo shows the caption and stores the value
            attr["choices"] = [[i["value"], i["caption"]] + ([i["description"]] if i["description"] else []) for i in e["items"]]
            if e.get("rule"):
                attr["choiceRule"] = e["rule"]
        return attr

    def add_struct_data(attr, aid):
        els = sdata.get("elements", {})
        if aid in els:
            # a new element: array iface slot 2 Insert, read back through the element attribute (modeldoc_structs.py);
            # an array of arrays also has its inner arrays' new element
            attr["element"] = els[aid]
            if aid + "[]" in els:
                attr["elementInner"] = els[aid + "[]"]
        attr.update({k: x for k, x in sdata.get("rules", {}).get(aid, {}).items() if k != "fn"})

    attrs = {}
    for ptr, v in src["attrs"].items():
        attr = make_attr(ptr, v)
        aid = v["owner"] + "." + v["key"]
        if aid in defaults:
            attr["default"] = defaults[aid]
        add_struct_data(attr, aid)
        attrs[aid] = attr
    # the struct types the attributes hold (directly or as array elements), with their members' rows
    structs, todo = {}, [x["kind"] for x in attrs.values()]
    while todo:
        k = todo.pop()
        while k and k.startswith("array:"):
            k = k[6:]
        if not k or k in structs or k not in sdata["structs"]:
            continue
        ids = []
        for ptr in sdata["structs"][k]["attrs"]:
            v = sdata["attrs"][ptr]
            attr = make_attr(ptr, v)
            aid = v["owner"] + "." + v["key"]
            if "default" in v:
                attr["default"] = v["default"]
            add_struct_data(attr, aid)
            attrs.setdefault(aid, attr)
            ids.append(aid)
            todo.append(attr["kind"])
        structs[k] = ids
    by_ptr = {p: v["owner"] + "." + v["key"] for p, v in src["attrs"].items()}
    descs = {}   # KV3 name -> (cpp or None, descriptor fields, attrs)
    for cpp, c in sorted(src["classes"].items()):
        ti = c["type_info"]
        if ti.get("name"):
            descs[ti["name"]] = (cpp, ti, [by_ptr[p] for p in c["attrs"]])
    for addr, ti in src.get("base_descriptors", {}).items():
        if ti.get("name") and ti["name"] not in descs:
            ti = dict(ti, addr=addr)
            descs[ti["name"]] = (None, ti, [])

    def chain(name):
        out = []
        while name and name in descs and name not in out:
            out.append(name)
            name = descs[name][1].get("base")
        return out

    def allowed_parents(name):
        """FUN_180751c40: at each level of the base chain (derived class first), every +0xa0 entry not yet seen is
        appended and marked seen; then the level's +0xd0 entries are only marked seen, so a class's removed parents
        hide the parents its bases list (not its own)."""
        seen, out = set(), []
        for n in chain(name):
            ti = descs[n][1]
            for p in ti.get("parents", []):
                if p not in seen:
                    seen.add(p)
                    out.append(p)
            for r in ti.get("removed_parents", []):
                seen.add(r)
        return out

    def auto_parents(name):
        """FUN_180751830: +0xb8 gathered through the base chain."""
        out = []
        for n in chain(name):
            out += [p for p in descs[n][1].get("auto_parents", []) if p not in out]
        return out

    def features(name):
        """FUN_1807521a0 (registry build FUN_1805e1930): a descriptor ORs its base's +0x4c into its own."""
        f = 0
        for n in chain(name):
            f |= descs[n][1]["features"]
        return f

    classes = {}
    for name, (cpp, ti, alist) in descs.items():
        feat = features(name)
        classes[name] = {
            "cpp": cpp, "base": ti.get("base"), "kind": ti["kind"], "abstract": ti["kind"] == 2,
            "list": ti["kind"] == 1, "description": ti.get("description") or "", "category": ti.get("category") or "",
            "categoryIcon": ti.get("category_icon") or "", "icon": ti.get("icon") or "", "dynamicIcon": ti["dynamic_icon"],
            "parents": ti.get("parents", []), "removedParents": ti.get("removed_parents", []),
            "allowedParents": allowed_parents(name), "autoParents": auto_parents(name),
            "replaceTags": ti.get("replace_tags", []), "scope": ti["scope"], "features": feat,
            # FUN_1807521c0: the registry drops a type whose feature bits are set and none is in the game's mask
            "registered": not (feat and not (feat & CS2_FEATURES)),
            "nameRule": ti["name_rule"], "hidden": bool(ti["hidden"]), "iconTint": bool(ti["icon_tint"]),
            "iconRecolor": bool(ti["icon_recolor"]), "anyChild": bool(ti["any_child"]),
            "boneContext": bool(ti["bone_context"]), "docKinds": ti["doc_kinds"], "attrs": alist,
            "descriptor": ti.get("addr"),
        }
        if cpp:
            # node vf 0x260: the "Add Attribute" submenu's {name, atom type} list (FUN_1800df630)
            vt = int(src["classes"][cpp]["vtable"], 16)
            aa = add_attr_list(img, base, struct.unpack_from("<Q", img, vt + ADD_ATTR_SLOT - base)[0])
            if aa:
                classes[name]["addAttrs"] = aa
            rk = ref_kind(img, base, struct.unpack_from("<Q", img, vt + REF_KIND_SLOT - base)[0])
            if rk != -1:
                classes[name]["refKind"] = rk
        if per_class.get(name):
            classes[name]["ctor"] = per_class[name]
        if extras.get(name):
            # node vf 52's keys after the attributes, for a fresh node, in write order ([[key, value], ...])
            classes[name]["extras"] = extras[name]
    # the app's key bindings (app init 0x1802001e0 loads tools/keybindings/modeldoc_editor_key_bindings.txt); an
    # input equal to a macro name takes the macro's text, as ParseBindingsKV3 does
    kb_path = os.path.join(paths.GAME, "core", "tools", "keybindings", "modeldoc_editor_key_bindings.txt")
    kb = keybindings.parse(open(kb_path, encoding="utf-8", errors="replace").read())
    bindings = [dict(b, input=kb["macros"].get(b["input"], b["input"])) for b in kb["bindings"]]
    getters = {int(c["type_info"]["fn"], 16): c["type_info"]["name"] for c in src["classes"].values() if c["type_info"].get("name")}
    for b in src.get("base_descriptors", {}).values():
        if b.get("fn"):
            getters.setdefault(int(b["fn"], 16), b["name"])
    registry = [n for n in registry_order(img, base, getters) if n in classes and classes[n]["registered"]]
    out = {"source": "modeldoc_editor.dll 20261124 (tools/re/modeldoc_attrs.py + modeldoc_nodes.py)",
           "format": {"name": fmt_name, "guid": guid}, "featureMask": CS2_FEATURES, "registry": registry, "classes": classes, "attrs": attrs,
           "structs": structs,
           "bindings": bindings}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    kinds = {}
    for v in attrs.values():
        kinds[v["kind"]] = kinds.get(v["kind"], 0) + 1
    print("%s %s: %d classes, %d attrs; kinds %s" % (fmt_name, guid, len(classes), len(attrs),
                                                    sorted(kinds.items(), key=lambda x: -x[1])[:12]))


if __name__ == "__main__":
    main()

"""modeldoc_nodes.py [attrs.json] [--out docs/data/modeldoc_nodes.json] -- ModelDoc's node catalog.

Input: modeldoc_attrs.py's output for modeldoc_editor.dll (out/modeldoc_attrs.json). Output: what the browser
ModelDoc editor needs to build, read and write node trees (docs/re/MODELDOC.md §3), compacted:

  {"source", "format": {"name", "guid"},
   "classes": {KV3 _class name: {"cpp", "base" (KV3 name of the base descriptor), "abstract", "description",
                "category", "categoryIcon", "icon", "parents" [KV3 names], "attrs" [attr ids in list order],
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
import keybindings  # noqa: E402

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("attrs", nargs="?", default=os.path.join(paths.OUT, "modeldoc_attrs.json"))
    ap.add_argument("--dll", default=os.path.join(paths.BINARIES, "modeldoc_editor_20261124.dll"))
    ap.add_argument("--out", default=os.path.join(paths.REPO, "docs", "data", "modeldoc_nodes.json"))
    a = ap.parse_args()
    src = json.load(open(a.attrs))
    import pefile
    pe = pefile.PE(a.dll, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()
    name_va = struct.unpack_from("<Q", img, FORMAT_NAME_PTR - base)[0]
    fmt_name = img[name_va - base: img.index(b"\0", name_va - base)].decode()
    guid = str(uuid.UUID(bytes_le=bytes(img[FORMAT_NAME_PTR - base + 8: FORMAT_NAME_PTR - base + 24])))

    attrs = {}
    for v in src["attrs"].values():
        t = value_type(v)
        attrs[v["owner"] + "." + v["key"]] = {"key": v["key"], "display": v["display"], "owner": v["owner"],
                                              "type": t, "kind": kind_of(t) if t else None}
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
        """FUN_180751c40: the union of +0xa0 over the base chain, derived class first, de-duplicated; a +0xd0 entry
        only enters the de-dup set, so it removes the base's entry of that name."""
        seen, out = set(), []
        for n in chain(name):
            ti = descs[n][1]
            for r in ti.get("removed_parents", []):
                seen.add(r)
            for p in ti.get("parents", []):
                if p not in seen:
                    seen.add(p)
                    out.append(p)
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
    # the app's key bindings (app init 0x1802001e0 loads tools/keybindings/modeldoc_editor_key_bindings.txt); an
    # input equal to a macro name takes the macro's text, as ParseBindingsKV3 does
    kb_path = os.path.join(paths.GAME, "core", "tools", "keybindings", "modeldoc_editor_key_bindings.txt")
    kb = keybindings.parse(open(kb_path, encoding="utf-8", errors="replace").read())
    bindings = [dict(b, input=kb["macros"].get(b["input"], b["input"])) for b in kb["bindings"]]
    out = {"source": "modeldoc_editor.dll 20261124 (tools/re/modeldoc_attrs.py + modeldoc_nodes.py)",
           "format": {"name": fmt_name, "guid": guid}, "featureMask": CS2_FEATURES, "classes": classes, "attrs": attrs,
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

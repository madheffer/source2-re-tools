"""rtti_families.py <inventory.json> <outdir> -- split a module's RTTI into the families that define Hammer.

Writes:
  dm_element_types.json   CDmElementFactory<T>: every datamodel element class the module can create (.vmap schema)
  tool_attr_classes.json  classes with a CToolAttr reflection table (property-editor surface), with attr types
  tools.json              CTool* / CMapTool* classes with bases and primary vtable (the editor tools)
  manipulators.json       *Manipulator classes (gizmos)
  map_nodes.json          CMap* classes (document node types)
  qt_widgets.json         Q* classes (Qt UI)
  classes.json            every class: bases + vtables
"""
import json, os, re, sys, collections

inv = json.load(open(sys.argv[1]))
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
rt = inv["rtti"]


def targs(mangled, tmpl):
    """Template arguments of ?$tmpl@... as class names (V/U types only)."""
    m = re.search(r"\?\$" + tmpl + r"@(.*)", mangled)
    if not m:
        return []
    return re.findall(r"[VU]([A-Za-z_][A-Za-z0-9_]*)@", m.group(1))


def entry(name):
    c = rt[name]
    vt = sorted(c["vtables"], key=lambda v: v["objoff"])
    return {"class": name, "bases": c["bases"], "vtable": vt[0]["addr"] if vt else None,
            "slots": vt[0]["slots"] if vt else 0, "secondary": [v["addr"] for v in vt[1:]]}


fam = collections.defaultdict(list)
attr = collections.defaultdict(set)
for n, c in rt.items():
    mg = c["mangled"]
    if "?$CDmElementFactory@" in mg:
        fam["dm"].extend(targs(mg, "CDmElementFactory")[:1])
    for t in ("CConcreteToolAttrGetSet", "CBaseConcreteToolAttr", "CToolAttrGetSetAccess",
              "CConcreteToolAttrSaveLoadHelper", "CDefaultToolAttrTableForStruct", "CConcreteToolAttr",
              "CConcreteToolAttrDirectMember", "CConcreteToolAttrGetForModify"):
        if "?$" + t + "@" in mg:
            a = targs(mg, t)
            if a:
                attr[a[0]].update(a[1:])
    if "?$" in mg:
        continue
    leaf = n.split("::")[-1]
    if re.match(r"C(Map)?Tool[A-Z]", leaf) or leaf.startswith("CHammerTool"):
        fam["tools"].append(entry(n))
    if leaf.endswith("Manipulator") or "Manipulator" in leaf:
        fam["manip"].append(entry(n))
    if leaf.startswith("CMap"):
        fam["map"].append(entry(n))
    if re.match(r"Q[A-Z]", leaf) or leaf.startswith("CQ"):
        fam["qt"].append(entry(n))

json.dump(sorted(set(fam["dm"])), open(os.path.join(out, "dm_element_types.json"), "w"), indent=1)
json.dump({k: sorted(v) for k, v in sorted(attr.items())}, open(os.path.join(out, "tool_attr_classes.json"), "w"), indent=1)
json.dump(fam["tools"], open(os.path.join(out, "tools.json"), "w"), indent=1)
json.dump(fam["manip"], open(os.path.join(out, "manipulators.json"), "w"), indent=1)
json.dump(fam["map"], open(os.path.join(out, "map_nodes.json"), "w"), indent=1)
json.dump(fam["qt"], open(os.path.join(out, "qt_widgets.json"), "w"), indent=1)
json.dump({n: entry(n) for n in rt}, open(os.path.join(out, "classes.json"), "w"), indent=0)
print({k: len(set(v)) if k == "dm" else len(v) for k, v in fam.items()}, "attr owners", len(attr))

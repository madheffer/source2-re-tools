"""inv_summary.py <inventory.json> -- static libraries, source files and RTTI class families of a module."""
import json, collections, re, sys

d = json.load(open(sys.argv[1]))
libs = collections.Counter()
files = collections.defaultdict(set)
for v in d["strings"].values():
    s = v["s"].lower().replace("\\", "/")
    for m in re.finditer(r"src/(?:public/)?([a-z0-9_]+)/(?:[a-z0-9_/]+/)?([a-z0-9_]+)\.(?:cpp|h|inl)", s):
        files[m.group(1)].add(m.group(2))
print("== source files by library (from assert/log paths)")
for lib, fs in sorted(files.items(), key=lambda kv: -len(kv[1])):
    print(f"{lib:24} {len(fs):3}  {', '.join(sorted(fs))}")

cl = d["rtti"]
print("\n== RTTI classes:", len(cl))
fam = collections.Counter()
for n in cl:
    leaf = n.split("::")[-1]
    if "?$" in n:
        m = re.search(r"\?\$([A-Za-z0-9_]+)@", n)
        fam["tmpl:" + (m.group(1) if m else "?")] += 1
        continue
    m = re.match(r"[CI]?((?:Map|Dme|Dm|Tool|Hammer|Mesh|Qt|Q|Asset|Scene|Anim|Particle|Entity|Nav|Tile|Path|Gizmo|Manip|Physics|Terrain|Sound|Fbx|Pulse|Vis|Light|Smart|Grid|Undo|Selection|Prefab|Static|Material|Model|Texture|Render|Panel|Widget|Editor|Command|Property)?[A-Z]?[a-z]*)", leaf)
    fam[m.group(1) if m else leaf[:6]] += 1
for k, v in fam.most_common(150):
    print(f"{v:5} {k}")

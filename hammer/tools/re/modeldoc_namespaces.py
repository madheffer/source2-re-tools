"""modeldoc_namespaces.py -- the name namespace of every ModelDoc node class, by running modeldoc_editor.dll's own
node vf 0x108.

Hammer: the name rule FUN_1805e1060(doc, ns, name, out) makes a node name unique inside one namespace table,
doc+0x98 + ns*0x20 (hash map +0x9c/+0xa0/+0xa8/+0xac, 0x18-byte entries {flags, name hash, node}); the namespace is
node vf 0x108. Every concrete class's vf 0x108 calls its own type-descriptor getter (the same function as vtable
slot 31) and returns desc+0x48 ("scope"; e.g. FUN_1805f4a30); CModelDocPhysicsFromRender 0x18069b150 inlines the
guarded getter. -1 = no namespace: FUN_1805e1060 keeps the name as given (after the "Node" fallback for an empty
one) and runs no uniqueness pass.

Here: the registry getters run first (they build the guarded descriptor statics), then each class's vf 0x108 is
run in unicorn on a zeroed fake node and eax is read. No constant table: the value is the one the dll returns.
A second column checks it against the descriptor read by modeldoc_attrs.py (type_info.scope).

usage: python modeldoc_namespaces.py [--dll binaries/modeldoc_editor_20261124.dll] [--attrs out/modeldoc_attrs.json]
                                     --out out/modeldoc_namespaces.json
"""
import argparse
import json
import struct

from unicorn.x86_const import UC_X86_REG_RAX

import modeldoc_attrs as M
from schema_dump import Image

VF_NAMESPACE = 0x108
INIT_MODELDOC_LIB = 0x1818e1b10   # DAT_1818e1b10, checked by FUN_1805e2120 (CModelDocNode ctor 0x1805f1fb0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default="binaries/modeldoc_editor_20261124.dll")
    ap.add_argument("--attrs", default="out/modeldoc_attrs.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    im = Image(a.dll)
    cat = json.load(open(a.attrs))
    rec = M.AttrRecorder(im, 0x180bf5d90, 0x180bf5d24)
    rec.u.mem_write(INIT_MODELDOC_LIB, b"\x01")
    for fn in M.registry_getters(im.img, im.base):
        rec.run(fn, 0, 0)
    out, bad = {}, {}
    for cn, c in sorted(cat["classes"].items()):
        ti = c["type_info"]
        name = ti.get("name")
        if not name:
            continue
        vf = im.q(int(c["vtable"], 16) + VF_NAMESPACE)
        node = rec.alloc(0x800)
        err = rec.run(vf, node, 0)
        if err:
            bad[name] = {"vf": hex(vf), "error": err}
            continue
        ns = struct.unpack("<i", struct.pack("<I", rec.u.reg_read(UC_X86_REG_RAX) & 0xFFFFFFFF))[0]
        out[name] = ns
        if ns != ti.get("scope"):
            bad[name] = {"vf": hex(vf), "vf_result": ns, "descriptor_scope": ti.get("scope")}
    json.dump(out, open(a.out, "w"), indent=1, sort_keys=True)
    print("classes %d, errors / mismatches vs descriptor +0x48: %d" % (len(out), len(bad)))
    for k, v in bad.items():
        print(" ", k, v)


if __name__ == "__main__":
    main()

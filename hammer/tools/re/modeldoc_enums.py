"""modeldoc_enums.py [--attrs out/modeldoc_attrs.json] [--out out/modeldoc_enums.json] -- every edit-kind-3 (choices
combo) attribute's choice list, run in the emulator (docs/re/MODELDOC.md §7, re2_props §5 / §5.1).

For each node class the attribute list is built (slot 7, as modeldoc_attrs.py does). For each kind-3 attribute (+0x28 == 3)
value slot 9 (vf 0x48) gives the value interface; its slot 2 (vf 0x10) is GetChoices(iface, provider, ctx, out). An
array attribute has no value interface: slot 10 (vf 0x50) gives the array interface, whose slot 5 (vf 0x28) is the
element GetChoices. A choice is 0x30 bytes: +0 value, +8 caption, +0x10, +0x18 description, +0x20 int64.

The stub patch implements CUtlString::SetDirect and FreeMemoryBlock. A list that comes back empty is run again with a
fake atom context (ctx+0x10 = 0x5801818e CModelDocAtom, ctx+0x18 = an atom), so member callbacks (attr+0x98, adj +0xa0)
run. Eleven lists are built from the document or a service and cannot be emulated; they carry their `rule` (RULES,
from the decompiles named there) and no items.

Output: {attr address: {owner, key, display, getchoices, array, items: [{value, caption, x10, description}], rule?}}.
modeldoc_nodes.py --enums folds it into the catalog as each attribute's `choices` / `choiceRule`.
"""
import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import modeldoc_attrs as ma  # noqa: E402
from schema_dump import Image  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8  # noqa: E402

# GetChoices built from the document or a service (re2_props §5.1): no emulated list.
RULES = {
    "local_attachment_offset_name": "doc: 0x1805d0970 loads the model at node+0xb8 synchronously and lists its CModel attachment table (+0x2d0 count, +0x2d8 entries) in index order (FUN_18091c110); value = caption = name",
    "local_attach_point_offset": "doc: 0x180744a10, the same rule on the model at node+0xc0",
    "hitgroupname": "service: 0x180694680, ToolService_001 vf 0x1e8 -> Source2Server001 vf 0x188 (schema enum HitGroup_t), cached once; value = caption = name",
    "group_id": "service: 0x1808073c0 -> FUN_18080a410, the same hit-group table; value = the int id, caption = name",
    "core_shape": "doc: 0x180862d90, the names (vf 0xd0) of every ClothShape node in the doc; empty names skipped",
    "shell_proxy": "doc: 0x1808630e0, the names of every ClothProxyMeshFile node; empty names skipped",
    "source_lod_group": "doc: 0x18078d6a0, the LODGroupList's LODGroupBase children each followed by its LODGroupBase descendants (FUN_180786620 mode 2); value = list index; LODGroupImpostor skipped but uses its index; caption 'LOD %d' or 'LOD %d (%s)'",
    "stream_name": "doc: 0x1808294f0 -> FUN_1808295e0, the stream names of the first ancestor's source mesh (FUN_180822a40, FUN_1808226a0), deduped case-sensitively, the current value appended when missing",
    "from_name": "doc: 0x1808294f0, the same rule as stream_name",
    "select_meshids": "doc: element GetChoices 0x180618fa0 -> 0x1806c9770, the mesh-ID names of the node's cached mesh (node+0xc0, count +0x1e0, entries +0x1e8, name at +8)",
}


def patch_stubs():
    orig = ma.AttrRecorder._on_stub

    def on_stub(self, uc, addr, size, data):
        if addr in self.imports:
            name = self.imports[addr].split("!", 1)[1]
            rcx, rdx, r8 = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8))
            if name == "?SetDirect@CUtlString@@QEAAXPEBDH@Z":
                b = bytes(uc.mem_read(rdx, r8)) if rdx and r8 else b""
                p = self.alloc(len(b) + 1)
                uc.mem_write(p, b + b"\0")
                uc.mem_write(rcx, struct.pack("<Q", p))
                return self._ret(rcx)
            if name == "?FreeMemoryBlock@CUtlString@@AEAAXXZ":
                return self._ret(0)
        return orig(self, uc, addr, size, data)
    ma.AttrRecorder._on_stub = on_stub


def choices(rec, a, atom):
    """Run the attribute's GetChoices; (getchoices address, array?, items)."""
    vt = rec.q(a)
    rec.call(rec.q(vt + 0x48), rcx=a)
    iface = rec.u.reg_read(UC_X86_REG_RAX)
    slot, array = 0x10, None
    if not iface:
        rec.call(rec.q(vt + 0x50), rcx=a)
        iface = rec.u.reg_read(UC_X86_REG_RAX)
        slot, array = 0x28, True
    if not iface:
        return None, array, []
    gc = rec.q(rec.q(iface) + slot)
    prov = rec.new({"provider": True}, "provider")
    ctx = rec.alloc(0x28)
    if atom:
        obj = rec.alloc(0x2000)
        rec.u.mem_write(obj, struct.pack("<Q", rec.vtable("atom")))
        rec.u.mem_write(ctx + 0x10, struct.pack("<I", 0x5801818e))
        rec.u.mem_write(ctx + 0x18, struct.pack("<Q", obj))
    vec = rec.alloc(0x20)
    rec.call(gc, rcx=iface, rdx=prov, r8=ctx, r9=vec)
    n = struct.unpack("<i", rec.u.mem_read(vec, 4))[0]
    mem = struct.unpack("<Q", rec.u.mem_read(vec + 8, 8))[0]
    items = []
    if 0 < n < 2000 and mem:
        for k in range(n):
            e = mem + 0x30 * k
            s = [rec.cstr(rec.q(e + o), 300) if rec.q(e + o) else "" for o in (0, 8, 0x10, 0x18)]
            items.append({"value": s[0], "caption": s[1], "x10": s[2], "description": s[3]})
    return hex(gc), array, items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--attrs", default=os.path.join(paths.OUT, "modeldoc_attrs.json"))
    ap.add_argument("--inv", default=os.path.join(paths.OUT, "inv_modeldoc_editor.json"))
    ap.add_argument("--dll", default=os.path.join(paths.BINARIES, "modeldoc_editor_20261124.dll"))
    ap.add_argument("--out", default=os.path.join(paths.OUT, "modeldoc_enums.json"))
    a = ap.parse_args()
    patch_stubs()
    im = Image(a.dll)
    by_vt, classes = ma.rtti_types(json.load(open(a.inv)))
    nodes = sorted(k for k, v in classes.items() if k == "CModelDocNode" or "CModelDocNode" in v[1])
    rec = ma.AttrRecorder(im, 0x180bf5d90, 0x180bf5d24)
    for n in nodes:   # build every class's attribute list so the attribute objects exist in the emulator
        lst = rec.alloc(0x20)
        rec.run(im.q(classes[n][0] + 8 * ma.SLOT_BUILD_ATTRS), 0, lst)
    src = json.load(open(a.attrs))["attrs"]
    out = {}
    for addr, v in src.items():
        if struct.unpack_from("<i", bytes.fromhex(v["raw"]), 0x28)[0] != 3:
            continue
        ent = {"owner": v["owner"], "key": v["key"], "display": v["display"]}
        if v["key"] in RULES:
            ent.update(getchoices=None, array=None, items=[], rule=RULES[v["key"]])
        else:
            gc, arr, items = choices(rec, int(addr, 16), False)
            if not items:
                gc, arr, items = choices(rec, int(addr, 16), True)
            ent.update(getchoices=gc, array=arr, items=items)
        out[addr] = ent
        print(v["owner"].replace("CModelDoc", ""), v["key"], len(ent["items"]), ent.get("rule", "")[:40])
    json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()

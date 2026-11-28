"""ui_buttons.py -- extract hammer.dll's static toolbar/button tables into docs/data/ui_buttons.json.

    python ui_buttons.py [--dll hammer]

Hammer's tool palette, selection-mode bar, global mode bar ("View:" toggles) and similar button rows
are static tables in .data. Each entry starts with three pointers:
    +0x00 icon      "game:tools/images/hammer/<name>.png"
    +0x08 icon when active ("..._activated.png")
    +0x10 label     ("Block Tool", "Vertices ", "Show helpers"...)
followed by the MurmurHash2 (seed 0x31415926, lowercased) of the bound command at +0x18, then
per-table extra fields. This finds every such entry, resolves the hash against every known command
name (docs/data/keybindings.json + bindings.json), and groups consecutive entries with the same
stride into tables, keeping their order (= button order).
"""
import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fnmap  # noqa: E402
import paths  # noqa: E402

M = 0x5bd1e995


def murmur2(data, seed=0x31415926):
    h = (seed ^ len(data)) & 0xFFFFFFFF
    i, n = 0, len(data)
    while n >= 4:
        k = struct.unpack_from("<I", data, i)[0]
        k = (k * M) & 0xFFFFFFFF
        k ^= k >> 24
        k = (k * M) & 0xFFFFFFFF
        h = ((h * M) & 0xFFFFFFFF) ^ k
        i += 4
        n -= 4
    if n >= 3:
        h ^= data[i + 2] << 16
    if n >= 2:
        h ^= data[i + 1] << 8
    if n >= 1:
        h ^= data[i]
        h = (h * M) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * M) & 0xFFFFFFFF
    h ^= h >> 15
    return h


def known_commands():
    names = {}
    kb = json.load(open(os.path.join(paths.REPO, "docs", "data", "keybindings.json"), encoding="utf-8"))
    for f in kb["files"].values():
        for b in f["bindings"]:
            names.setdefault(murmur2(b["command"].lower().encode()), (b["context"], b["command"]))
    bd = json.load(open(os.path.join(paths.REPO, "docs", "data", "bindings.json"), encoding="utf-8"))
    for d in bd["descriptors"]:
        for c in d["commands"]:
            names.setdefault(murmur2(c["command"].lower().encode()), (d.get("context"), c["command"]))
    return names


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dll", default="hammer")
    ap.add_argument("--out", default=os.path.join(paths.REPO, "docs", "data", "ui_buttons.json"))
    a = ap.parse_args()
    im = fnmap.load_image(paths.binary(a.dll))
    cmds = known_commands()

    def s(p):
        return im.cstring(p - im.base) if p and p > im.base else None

    entries = []
    for r in sorted(im.reloc):
        if im.section_of(r) != ".data":
            continue
        icon = s(im.u64(r))
        if not icon or "tools/images/" not in icon or not icon.endswith(".png"):
            continue
        act = s(im.u64(r + 8))
        label = s(im.u64(r + 16))
        if act is None or not act.endswith(".png") or label is None or "tools/images/" in label:
            continue
        h = struct.unpack("<I", im.read(r + 24, 4))[0]
        ctx, cmd = cmds.get(h, (None, None))
        entries.append({"addr": "%#x" % im.va(r), "icon": icon.split("tools/images/")[1], "icon_active": act.split("tools/images/")[1],
                        "label": label, "hash": "%#010x" % h, "context": ctx, "command": cmd})
    # group into tables: consecutive entries with one stride
    tables, cur = [], []
    for e in entries:
        if cur:
            gap = int(e["addr"], 16) - int(cur[-1]["addr"], 16)
            stride = int(cur[1]["addr"], 16) - int(cur[0]["addr"], 16) if len(cur) > 1 else gap
            if gap > 0x60 or (len(cur) > 1 and gap != stride):
                tables.append(cur)
                cur = []
        cur.append(e)
    if cur:
        tables.append(cur)
    # View type / render mode menu table (entry 0x30): +0 u64 (high dword: view type), +8 u64 (low
    # dword: render mode, -1 = the type's default), +0x10 u32 hash, +0x18 menu name ("3d All
    # Lighting"), +0x20 short name shown on the view ("All Lighting"), +0x28 callback or 0.
    views = []
    anchor = next((r for r in im.reloc if s(im.u64(r)) == "3d All Lighting"), None)
    if anchor is not None:
        e0 = anchor - 0x18
        def raw(p):  # string at a relocated pointer, "" included
            q = im.u64(p)
            if p not in im.reloc or not q:
                return None
            o = im.off(q - im.base)
            end = im.data.find(bytes(1), o, o + 256)
            return bytes(im.data[o:end]).decode("utf-8", "replace") if end >= 0 else None
        while raw(e0 - 0x30 + 0x18) is not None:
            e0 -= 0x30
        e = e0
        while True:
            long_, short = raw(e + 0x18), raw(e + 0x20)
            if long_ is None or long_.startswith("game:"):
                break
            vt = struct.unpack("<i", im.read(e + 4, 4))[0]
            mode = struct.unpack("<i", im.read(e + 8, 4))[0]
            views.append({"addr": "%#x" % im.va(e), "menu": long_ or "", "label": short or "", "view_type": vt, "render_mode": mode,
                          "separator": not long_})
            e += 0x30
    out = {"dll": os.path.basename(paths.binary(a.dll)), "views": views, "tables": [
        {"addr": t[0]["addr"], "stride": (int(t[1]["addr"], 16) - int(t[0]["addr"], 16)) if len(t) > 1 else None, "buttons": t}
        for t in tables]}
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
    for t in out["tables"]:
        print("%s stride %s: %s" % (t["addr"], t["stride"], " | ".join("%s%s" % (b["label"].strip(), "" if b["command"] else "(?)") for b in t["buttons"])))
    print("%d buttons in %d tables, %d commands unresolved" % (len(entries), len(tables), sum(1 for e in entries if not e["command"])))


if __name__ == "__main__":
    main()

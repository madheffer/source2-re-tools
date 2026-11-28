"""inventory.py <dll> --out <json> -- a stripped Valve tool DLL's surface, from the PE alone.

Collects what tells a module's architecture before any decompile:
  exports, imports (per DLL), RTTI classes with their base lists and vtables,
  interface version strings (Foo001), Qt meta-object class names, console
  commands and convars (name strings whose next string looks like help text),
  file extensions, source paths left in asserts, and every string with the
  functions that reference it (lea rip-relative), so a string search lands
  on code.

Output JSON keys: dll, imageBase, sha256, exports, imports, rtti, interfaces,
qt_classes, src_paths, extensions, strings (only those referenced by code).
"""
import argparse, bisect, hashlib, json, re, struct, collections
import pefile


def load(path):
    pe = pefile.PE(path, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY[d] for d in (
        "IMAGE_DIRECTORY_ENTRY_EXPORT", "IMAGE_DIRECTORY_ENTRY_IMPORT", "IMAGE_DIRECTORY_ENTRY_EXCEPTION")])
    return pe


def func_starts(pe):
    s = sorted({e.struct.BeginAddress for e in getattr(pe, "DIRECTORY_ENTRY_EXCEPTION", [])})
    return s


def cstr(img, off, maxlen=400):
    end = img.find(b"\0", off, off + maxlen)
    if end <= off:
        return None
    b = img[off:end]
    if all(32 <= c < 127 or c in (9, 10, 13) for c in b):
        return b.decode("latin1")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dll"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw = open(a.dll, "rb").read()
    pe = load(a.dll)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()
    out = {"dll": a.dll, "imageBase": hex(base), "sha256": hashlib.sha256(raw).hexdigest(),
           "timestamp": pe.FILE_HEADER.TimeDateStamp}

    out["exports"] = [{"name": (e.name or b"").decode(), "addr": hex(base + e.address)}
                      for e in pe.DIRECTORY_ENTRY_EXPORT.symbols] \
        if hasattr(pe, "DIRECTORY_ENTRY_EXPORT") else []
    imps = {}
    iat = {}
    for d in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        names = []
        for i in d.imports:
            n = i.name.decode() if i.name else "#%d" % i.ordinal
            names.append(n); iat[i.address - base] = d.dll.decode() + "!" + n
        imps[d.dll.decode()] = names
    out["imports"] = imps

    # code sections
    text = [s for s in pe.sections if s.Characteristics & 0x20000000]
    starts = func_starts(pe)

    def owner(rva):
        i = bisect.bisect_right(starts, rva) - 1
        return starts[i] if i >= 0 else None

    # string references: lea r, [rip+disp32]  (48/4C 8D modrm with mod=00 rm=101)
    refs = collections.defaultdict(set)
    for s in text:
        lo = s.VirtualAddress; data = img[lo:lo + s.Misc_VirtualSize]
        for m in re.finditer(rb"[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", data):
            p = m.start()
            disp = struct.unpack_from("<i", data, p + 3)[0]
            tgt = lo + p + 7 + disp
            if 0 < tgt < len(img):
                refs[tgt].add(lo + p)
    strings = {}
    for tgt, sites in refs.items():
        st = cstr(img, tgt)
        if st and len(st) >= 3:
            fns = sorted({owner(x) for x in sites if owner(x) is not None})
            strings[hex(base + tgt)] = {"s": st, "fns": [hex(base + f) for f in fns[:40]], "n": len(fns)}
    out["strings"] = strings

    # RTTI: TypeDescriptors ".?AV" / ".?AU"
    rtti = {}
    for m in re.finditer(rb"\.\?A[VU]([^\0]{1,300}?)@@\0", img):
        td = m.start() - 0x10
        rtti[td] = m.group(0)[:-1].decode("latin1")
    # Complete object locators -> vtables; class hierarchy descriptors -> bases
    td_set = set(rtti)
    classes = {}
    # every 8-aligned qword in the image, value -> positions (for COL back-references)
    qw = collections.defaultdict(list)
    for p in range(0, len(img) - 8, 8):
        v = struct.unpack_from("<Q", img, p)[0]
        if base <= v < base + len(img):
            qw[v].append(p)
    class _Img:
        pass
    # scan for COLs (signature 1, x64): pTypeDescriptor at +12 must be a known TD
    for m in re.finditer(rb"\x01\x00\x00\x00", img):
        off = m.start()
        if off % 4 or off + 24 > len(img):
            continue
        if True:
            tdr = struct.unpack_from("<I", img, off + 12)[0]
            if tdr in td_set:
                chd = struct.unpack_from("<I", img, off + 16)[0]
                objoff = struct.unpack_from("<I", img, off + 4)[0]
                name = rtti[tdr]
                c = classes.setdefault(name, {"vtables": [], "bases": None})
                for p in qw.get(base + off, []):
                    vt = p + 8
                    # count slots: consecutive pointers into code
                    n = 0
                    while n < 2000:
                        v = struct.unpack_from("<Q", img, vt + 8 * n)[0] - base
                        if not any(t.VirtualAddress <= v < t.VirtualAddress + t.Misc_VirtualSize for t in text):
                            break
                        n += 1
                    c["vtables"].append({"addr": hex(base + vt), "objoff": objoff, "slots": n})
                if c["bases"] is None and 0 < chd < len(img) - 16:
                    nb = struct.unpack_from("<I", img, chd + 8)[0]
                    arr = struct.unpack_from("<I", img, chd + 12)[0]
                    bases = []
                    if nb < 200:
                        for i in range(nb):
                            bcd = struct.unpack_from("<I", img, arr + 4 * i)[0]
                            btd = struct.unpack_from("<I", img, bcd)[0]
                            bases.append(rtti.get(btd, "?"))
                    c["bases"] = bases[1:]
    def demangle(n):
        n = n[4:-2] if n.endswith("@@") else n[4:]
        parts = n.split("@")
        return "::".join(reversed([p for p in parts if p])) if "?$" not in n else n
    out["rtti"] = {demangle(k): {"mangled": k, **v, "bases": [demangle(b) for b in (v["bases"] or [])]}
                   for k, v in sorted(classes.items())}

    allstr = [v["s"] for v in strings.values()]
    out["interfaces"] = sorted({s for s in allstr if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*[A-Za-z_]0\d\d", s)})
    out["src_paths"] = sorted({s for s in allstr if re.search(r"\.(cpp|h|inl)\b", s) and ("\\" in s or "/" in s)})
    out["extensions"] = sorted({m for s in allstr for m in re.findall(r"\.(v[a-z0-9_]{2,12})\b", s)})
    # Qt moc string data: class names appear as the first entry of qt_meta_stringdata; take
    # strings that are class names referenced from metaObject (heuristic: CamelCase prefixed Q or C/H, no spaces)
    rawq = set(re.findall(rb"\0(C[A-Z][A-Za-z0-9_]{3,60})\0", img))
    out["qt_like_names"] = sorted(x.decode() for x in rawq)[:20000]
    json.dump(out, open(a.out, "w"), indent=1)
    print(a.out, {k: len(v) for k, v in out.items() if isinstance(v, (list, dict))})


if __name__ == "__main__":
    main()

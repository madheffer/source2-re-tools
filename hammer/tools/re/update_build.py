"""update_build.py -- carry the reverse engineering over to a new CS2 build of the DLLs we rely on.

    python update_build.py status                  # what changed in the game install
    python update_build.py run                     # dry run: everything into out/update_<build>/
    python update_build.py run --apply             # rewrite the repository for the new build
    python update_build.py run --apply --ghidra    # also import the new hammer.dll into Ghidra

The tracked DLLs, their archived builds and hashes live in tools/re/builds.json.

What `run` does:
  1. Hashes each tracked DLL under game/bin/win64 and sorts it into
       unchanged   same SHA-256 as the archived build;
       restamped   only the PE header, debug directory / CodeView record and the signature
                   overlay differ (Valve re-signed it): every address stays valid;
       rebuilt     code or data moved: every address is remapped with fnmap.py.
     A changed DLL is copied to tools/re/binaries/<stem>_<build>.dll (build = file date).
  2. For each rebuilt DLL, builds the function/data map and checks it independently:
     every RTTI vtable (found by class name in both builds) must map onto the new vtable, and
     every vtable slot onto the new slot. A failed check stops the run.
  3. Rewrites every address of that DLL: tools/re/names/manual_*.json (and the notes in them),
     the harvested <stem>_<build>.json name lists, docs/*.md, docs/re/*.md and docs/data/*.json
     (hammer.dll addresses only: the docs cite that DLL). The old manual files are archived in
     tools/re/names/archive/<old>/.
  4. Bumps builds.json, then regenerates what derives from the PE: out/inv_hammer.json, the
     merged/apply name lists (make_names.py), docs/ADDRESSES.md, docs/VERIFY.md
     (verify_names.py), the trace tool's hash gate, and build ids in the doc headers.
     It re-extracts docs/data/bindings.json from the new hammer.dll with bindings.py and compares
     it with the remapped copy as a further check of the map.
  5. Writes docs/updates/<old>_to_<new>.md: what changed per DLL, the match statistics, and the
     list to re-read: hand-named functions and doc-cited code whose bytes changed (their
     behaviour may differ), plus any address that could not be mapped.
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

ADDR = re.compile(r"(?<![0-9A-Za-z_])(0x)?(18[0-9a-fA-F]{7})(?![0-9A-Za-z_])")
PY = sys.executable


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def game_dll(d):
    return os.path.join(paths.BIN, *d["game_path"].split("/"))


def archived(d, build=None):
    return os.path.join(paths.BINARIES, "%s_%s.dll" % (d["stem"], build or d["build"]))


def allowed_ranges(path):
    """File ranges a re-sign may touch: headers, debug directory + its data, the overlay."""
    import pefile
    pe = pefile.PE(path, fast_load=True)
    rng = [(0, pe.OPTIONAL_HEADER.SizeOfHeaders)]
    end = max(s.PointerToRawData + s.SizeOfRawData for s in pe.sections)
    rng.append((end, 1 << 40))
    dd = pe.OPTIONAL_HEADER.DATA_DIRECTORY[6]
    if dd.Size:
        off = pe.get_offset_from_rva(dd.VirtualAddress)
        rng.append((off, off + dd.Size))
        import struct
        for i in range(dd.Size // 28):
            e = struct.unpack_from("<IIHHIIII", pe.__data__, off + 28 * i)
            if e[7] and e[5]:
                rng.append((e[7], e[7] + e[5]))
    return rng


def classify(old, new):
    if sha256(old) == sha256(new):
        return "unchanged"
    import numpy as np
    a = np.fromfile(old, np.uint8)
    b = np.fromfile(new, np.uint8)
    if len(a) != len(b):
        return "rebuilt"
    diff = np.nonzero(a != b)[0]
    rng = allowed_ranges(old) + allowed_ranges(new)
    ok = np.zeros(len(diff), bool)
    for lo, hi in rng:
        ok |= (diff >= lo) & (diff < hi)
    return "restamped" if ok.all() else "rebuilt"


def status(man):
    out = {}
    for alias, d in man["dlls"].items():
        g = game_dll(d)
        if not os.path.exists(g):
            out[alias] = ("missing", None)
            continue
        out[alias] = (classify(archived(d), g), g)
    return out


# ---- address rewriting -------------------------------------------------------------------------
class Rewriter:
    def __init__(self, fm, base):
        self.fm, self.base, self.cache = fm, base, {}
        self.unmapped = {}
        self.methods = {}

    def map(self, va):
        if va not in self.cache:
            if self.fm is None:
                self.cache[va] = (va, "identity")
            else:
                self.cache[va] = self.fm.translate(va)
        return self.cache[va]

    def text(self, s, where):
        def sub(m):
            va = int(m.group(2), 16)
            if va == self.base:
                return m.group(0)
            new, how = self.map(va)
            self.methods[how] = self.methods.get(how, 0) + 1
            if new is None:
                self.unmapped.setdefault(va, set()).add(where)
                return m.group(0)
            h = "%x" % new
            if m.group(2).isupper():
                h = h.upper()
            return (m.group(1) or "") + h
        return ADDR.sub(sub, s)


def rewrite_file(path, rw, where=None):
    s = open(path, encoding="utf-8").read()
    t = rw.text(s, where or os.path.relpath(path, paths.REPO))
    if t != s:
        open(path, "w", encoding="utf-8", newline="").write(t)
        return True
    return False


# ---- run ---------------------------------------------------------------------------------------
def log(*a):
    print(*a, flush=True)


def run(args):
    man = paths.manifest()
    old = man["current"]
    st = status(man)
    for alias, (k, _) in st.items():
        log("  %-7s %-10s %s" % (alias, k, man["dlls"][alias]["game_path"]))
    changed = {a: g for a, (k, g) in st.items() if k in ("restamped", "rebuilt")}
    if not changed:
        log("nothing changed: build %s is current" % old)
        return 0
    hd = man["dlls"]["hammer"]
    stamp = os.path.getmtime(game_dll(hd)) if "hammer" in changed else max(os.path.getmtime(g) for g in changed.values())
    new = args.build or datetime.date.fromtimestamp(stamp).strftime("%Y%m%d")
    if new == old:
        new += "b"
    log("build %s -> %s" % (old, new))
    work = os.path.join(paths.OUT, "update_%s" % new)
    os.makedirs(work, exist_ok=True)

    # 1. archive binaries
    for alias, d in man["dlls"].items():
        dst = archived(d, new)
        if not os.path.exists(dst):
            src = changed.get(alias) or archived(d)
            shutil.copy2(src, dst)

    # 2. maps
    import fnmap
    maps, checks, stats = {}, {}, {}
    for alias, d in man["dlls"].items():
        kind = st[alias][0]
        if kind != "rebuilt":
            maps[alias] = None
            continue
        log("mapping %s ..." % d["stem"])
        fm = fnmap.build_map(archived(d), archived(d, new), log=lambda *a: log(*a))
        ok, bad, slots, sbad = check_map(fm)
        checks[alias] = {"vtables": ok, "vtable_bad": bad, "slots": slots, "slot_bad": sbad}
        log("  check: %d vtables (%d bad), %d slots (%d bad)" % (ok, bad, slots, sbad))
        if bad or sbad:
            log("map check FAILED for %s; stopping (nothing in the repository was changed)" % d["stem"])
            return 2
        maps[alias] = fm
        changed_fns = [x for x in fm.fwd if not fm.same(x)]
        stats[alias] = {"functions": len(fm.a.chunks), "matched": len(fm.fwd), "data": len(fm.dfwd),
                        "changed": [fm.a.va(x) for x in changed_fns],
                        "how": dict(__import__("collections").Counter(fm.how.values()))}
        json.dump(fm.to_json(), open(os.path.join(work, "map_%s.json" % d["stem"]), "w"))

    # 3. rewrite (into the work dir on a dry run)
    root = paths.REPO if args.apply else os.path.join(work, "repo")
    if not args.apply:
        for rel in ["docs", os.path.join("tools", "re", "names"), os.path.join("tools", "trace")]:
            src, dst = os.path.join(paths.REPO, rel), os.path.join(root, rel)
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("archive"))
    names_dir = os.path.join(root, "tools", "re", "names")
    hm = maps.get("hammer")
    rw = Rewriter(hm, int(paths.manifest()["dlls"]["hammer"].get("base", "0x180000000"), 16) if False else 0x180000000)

    if args.apply:
        arch = os.path.join(names_dir, "archive", old)
        os.makedirs(arch, exist_ok=True)
        for f in glob.glob(os.path.join(names_dir, "manual_*.json")):
            shutil.copy2(f, arch)
    touched = []
    for f in sorted(glob.glob(os.path.join(names_dir, "manual_*.json"))):
        if rewrite_file(f, rw, os.path.relpath(f, root)):
            touched.append(f)
    # harvested per-DLL name lists: <stem>_<old>.json -> <stem>_<new>.json
    for alias, d in man["dlls"].items():
        src = os.path.join(names_dir, "%s_%s.json" % (d["stem"], old))
        if not os.path.exists(src):
            continue
        dst = os.path.join(names_dir, "%s_%s.json" % (d["stem"], new))
        shutil.copy2(src, dst)
        r = rw if alias == "hammer" else Rewriter(maps.get(alias), 0x180000000)
        rewrite_file(dst, r, os.path.relpath(dst, root))
        if r is not rw and r.unmapped:
            log("  %s: %d unmapped addresses in harvested names" % (d["stem"], len(r.unmapped)))
    docs = sorted(glob.glob(os.path.join(root, "docs", "*.md")) + glob.glob(os.path.join(root, "docs", "re", "*.md"))
                  + glob.glob(os.path.join(root, "docs", "data", "*.json")))
    docs = [p for p in docs if os.path.basename(p) not in ("ADDRESSES.md", "VERIFY.md")]
    for p in docs:
        if rewrite_file(p, rw, os.path.relpath(p, root)):
            touched.append(p)
    log("rewrote %d files; address methods %s; %d unmapped" % (len(touched), rw.methods, len(rw.unmapped)))

    # build ids in doc headers and the trace gate
    new_sha = sha256(archived(hd, new))
    for p in docs + [os.path.join(root, "README.md") if args.apply else None,
                     os.path.join(root, "tools", "trace", "trace_commands.py")]:
        if not p or not os.path.exists(p) or p.endswith(".json"):
            continue
        s = open(p, encoding="utf-8").read()
        t = re.sub(r"(hammer\.dll |[Bb]uild:? (?:hammer\.dll )?|build |hammer\.dll` \| |hammer_)" + old, lambda m: m.group(1) + new, s)
        t = t.replace(hd["sha256"], new_sha).replace(hd["sha256"][:8] + "…" + hd["sha256"][-6:], new_sha[:8] + "…" + new_sha[-6:])
        t = re.sub(r'BUILD_SHA = "[0-9a-f]{64}"', 'BUILD_SHA = "%s"' % new_sha, t)
        if t != s:
            open(p, "w", encoding="utf-8", newline="").write(t)

    # 4. manifest + regeneration
    man2 = json.loads(json.dumps(man))
    man2["history"].append({"build": old, "dlls": {a: {"sha256": d["sha256"]} for a, d in man["dlls"].items()}})
    man2["current"] = new
    for alias, d in man2["dlls"].items():
        p = archived(d, new)
        d["build"], d["sha256"], d["size"] = new, sha256(p), os.path.getsize(p)
        d["last_change"] = st[alias][0]
    unm = {"%#x" % k: sorted(v) for k, v in sorted(rw.unmapped.items())}
    result = {"old": old, "new": new, "status": {a: k for a, (k, _) in st.items()}, "checks": checks,
              "stats": {a: {k: v for k, v in s.items() if k != "changed"} for a, s in stats.items()},
              "unmapped": unm}
    review = review_list(stats, names_dir, docs, root, maps)
    result["review"] = review
    json.dump(result, open(os.path.join(work, "result.json"), "w"), indent=1)
    report = write_report(result, stats, os.path.join(root, "docs", "updates", "%s_to_%s.md" % (old, new)))
    log("report: %s" % report)
    if not args.apply:
        log("dry run: nothing in the repository changed; preview under %s" % work)
        return 0
    json.dump(man2, open(paths.MANIFEST, "w"), indent=1)
    regenerate(new, work, maps.get("hammer"))
    if args.ghidra:
        ghidra_import(new)
    return 0


def check_map(fm):
    """Independent check against RTTI: every vtable (by class name) and every vtable slot must map
    onto the new build's. A pair the references produced that RTTI contradicts counts as bad."""
    a, b = fm.a, fm.b
    va, vb = a.rtti_vtables(), b.rtti_vtables()
    ok = slots = sbad = 0
    bad = len(getattr(fm, "rtti_conflicts", []))
    for n, lst in va.items():
        if n not in vb or len(vb[n]) != len(lst):
            continue
        for x, y in zip(lst, vb[n]):
            t, _ = fm.translate(a.va(x))
            if t == b.va(y):
                ok += 1
            else:
                bad += 1
            for k in range(512):
                p, q = a.u64(x + 8 * k), b.u64(y + 8 * k)
                if not p or not a.is_code(p - a.base):
                    break
                tt = fm.fwd.get(p - a.base)
                if tt is None:
                    continue
                slots += 1
                if q is None or tt != q - b.base:
                    sbad += 1
    return ok, bad, slots, sbad


def review_list(stats, names_dir, docs, root, maps):
    """Hand-named functions and doc-cited functions (old addresses) whose bytes changed."""
    s = stats.get("hammer")
    if not s:
        return []
    fm = maps["hammer"]
    changed = set(s["changed"])
    out = []
    for f in sorted(glob.glob(os.path.join(paths.NAMES, "manual_*.json"))):
        for e in json.load(open(f, encoding="utf-8"))["functions"]:
            a = int(e["addr"], 16)
            if a in changed:
                new, _ = fm.translate(a)
                out.append({"old": "%#x" % a, "new": "%#x" % new if new else None, "name": e["name"], "file": os.path.basename(f)})
    named = {r["old"] for r in out}
    for p in glob.glob(os.path.join(paths.REPO, "docs", "re", "*.md")):
        for ln, line in enumerate(open(p, encoding="utf-8"), 1):
            for m in ADDR.finditer(line):
                a = int(m.group(2), 16)
                c = fm.a.containing(fm.a.rva(a))
                if c and fm.a.va(c.start) in changed and "%#x" % fm.a.va(c.start) not in named:
                    out.append({"old": "%#x" % fm.a.va(c.start), "cited": "%s:%d" % (os.path.relpath(p, paths.REPO), ln)})
    return out


def write_report(result, stats, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    L = ["# Build update %s → %s" % (result["old"], result["new"]), "",
         "Generated by `tools/re/update_build.py`. Addresses below the line are in the **old** build unless marked.", "",
         "## DLLs", "", "| DLL | change | functions | matched | changed bytes | map check |", "|---|---|---|---|---|---|"]
    for a, k in result["status"].items():
        s = stats.get(a)
        c = result["checks"].get(a)
        L.append("| %s | %s | %s | %s | %s | %s |" % (
            a, k, s["functions"] if s else "", s["matched"] if s else "", len(s["changed"]) if s else "",
            "%d/%d vtables, %d/%d slots" % (c["vtables"], c["vtables"] + c["vtable_bad"], c["slots"] - c["slot_bad"], c["slots"]) if c else
            ("identical code" if k == "restamped" else "")))
    L += ["", "`restamped`: only the header, debug record and signature differ, so addresses are unchanged. "
          "`rebuilt`: remapped. The map is accepted only when every RTTI vtable and slot agrees.", ""]
    for a, s in result["stats"].items():
        L.append("- %s match methods: %s" % (a, ", ".join("%s %d" % kv for kv in sorted(s["how"].items()))))
    L += ["", "## Re-read (behaviour may have changed)", ""]
    if result["review"]:
        L += ["| old | new | name / citation |", "|---|---|---|"]
        for r in result["review"]:
            L.append("| `%s` | `%s` | %s |" % (r["old"], r.get("new") or "", r.get("name") or r.get("cited")))
    else:
        L.append("None: every hand-named or doc-cited function is byte-identical apart from addresses.")
    L += ["", "All functions whose bytes changed (hammer.dll, old addresses): " +
          ", ".join("`%x`" % v for v in stats.get("hammer", {}).get("changed", [])[:400]), ""]
    L += ["## Unmapped addresses", ""]
    if result["unmapped"]:
        for a, w in result["unmapped"].items():
            L.append("- `%s` in %s" % (a, ", ".join(w[:4])))
    else:
        L.append("None.")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    return path


def bindings_args(fm):
    """bindings.py's defaults are addresses of the build it was written for (hash function, std::function
    swap, string hash wrapper, command pollers): translate each through the map."""
    import re as _re
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bindings.py"), encoding="utf-8").read()
    out = []
    for opt in ("--hash", "--swap", "--hashstr", "--poll"):
        m = _re.search(r'add_argument\("%s", default="([^"]+)"' % opt, src)
        if not m:
            continue
        vals = []
        for v in m.group(1).split(","):
            nv, how = fm.translate(int(v, 16)) if fm else (int(v, 16), "identity")
            if nv is None:
                log("  bindings: %s %s did not map (%s); keeping it" % (opt, v, how))
                nv = int(v, 16)
            vals.append("%#x" % nv)
        out += [opt, ",".join(vals)]
    return out


def regenerate(new, work, fm=None):
    re_dir = os.path.dirname(os.path.abspath(__file__))
    hdll = paths.binary("hammer")

    def sh(cmd):
        log("  $ " + " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(cmd)))
        r = subprocess.run(cmd, cwd=re_dir, capture_output=True, text=True)
        if r.returncode:
            log(r.stdout[-2000:], r.stderr[-2000:])
        return r.returncode

    import importlib
    importlib.reload(paths)
    hdll = paths.binary("hammer")
    sh([PY, "inventory.py", hdll, "--out", os.path.join(paths.OUT, "inv_hammer.json")])
    # bindings: re-extract from the new PE and compare with the remapped file
    fresh = os.path.join(work, "bindings_fresh.json")
    if sh([PY, "bindings.py", hdll, "--out", fresh] + bindings_args(fm)) == 0:
        mapped = json.load(open(os.path.join(paths.REPO, "docs", "data", "bindings.json")))
        got = json.load(open(fresh))
        # the "dll" field names the input file, which differs by construction
        same = json.dumps({k: v for k, v in mapped.items() if k != "dll"}, sort_keys=True) == json.dumps({k: v for k, v in got.items() if k != "dll"}, sort_keys=True)
        log("  bindings: re-extracted %s the remapped copy" % ("matches" if same else "DIFFERS from"))
        if not same:
            shutil.copy2(fresh, os.path.join(paths.REPO, "docs", "data", "bindings.json"))
            log("  bindings: kept the re-extracted file (the PE is the truth); see %s" % fresh)
    # the other PE / game-data extracts
    sh([PY, "ui_buttons.py"])
    sh([PY, "keybindings.py"])
    sh([PY, os.path.join("names", "make_names.py"), "--build", new])
    sh([PY, "address_doc.py"])
    sh([PY, "verify_names.py", "--report", os.path.join(paths.REPO, "docs", "VERIFY.md")])


def ghidra_import(new):
    log("Ghidra: stop tools/re/reva_serve.py first (it holds the project lock).")
    head = os.path.join(paths.GHIDRA_INSTALL, "support", "analyzeHeadless.bat")
    dll = paths.binary("hammer")
    stage = os.path.join(paths.STAGING, new)
    os.makedirs(stage, exist_ok=True)
    shutil.copy2(dll, os.path.join(stage, "hammer.dll"))
    cmd = [head, paths.GHIDRA_PROJECTS, paths.GHIDRA_PROJECT + "/" + new, "-import", os.path.join(stage, "hammer.dll"),
           "-scriptPath", paths.GHIDRA_SCRIPTS, "-postScript", "ApplyNamesNs.java",
           os.path.join(paths.NAMES, "hammer_%s.apply.tsv" % new)]
    log("  $ " + " ".join(cmd))
    subprocess.run(cmd)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    r = sub.add_parser("run")
    r.add_argument("--apply", action="store_true")
    r.add_argument("--build")
    r.add_argument("--ghidra", action="store_true")
    args = ap.parse_args()
    if args.cmd == "status":
        for a, (k, g) in status(paths.manifest()).items():
            print("%-7s %-10s %s" % (a, k, g or ""))
        return 0
    return run(args)


if __name__ == "__main__":
    sys.exit(main())

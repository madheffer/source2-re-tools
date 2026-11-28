"""verify_names.py -- check every hand-kept address and every address the docs cite against a build.

    python verify_names.py [--dll hammer] [--report docs/VERIFY.md]

Per entry of tools/re/names/manual_*.json:
  f-start      kind f sits on a function start (a .pdata entry, or a leaf that is called or
               address-taken)                                                      -> ok
  f-mid        kind f falls inside a function (reported with that function + offset) -> error
  f-nocode     kind f is not in an executable section                               -> error
  l-code       kind l (data) sits in code                                          -> warning
  vtable       a name that says vftable/vtbl is a RTTI vtable start (or a slot of one) -> else error
  evidence     a string quoted in the note ('...' / "...") is referenced by the function, one of
               its fragments, or a direct callee                                    -> else warning
  dup-addr     one address, different names across files                           -> error
  dup-name     one name at several addresses (overloads aside, worth a look)       -> warning
Docs: every 0x18xxxxxxx / 18xxxxxxx hex address in docs/*.md and docs/re/*.md must lie inside an
image section; the report counts which are function starts, inside functions, or data.
Exit status 1 when there is an error.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fnmap  # noqa: E402
import paths  # noqa: E402

QUOTED = re.compile(r"""(?<![A-Za-z0-9])'([^'\n]{4,}?)'(?![A-Za-z0-9])|(?<![A-Za-z0-9])"([^"\n]{4,}?)"(?![A-Za-z0-9])""")
PLACEHOLDER = re.compile(r"<[^>]*>|\.\.\.|…|%[-+ #0-9.]*[a-zA-Z]")


def quoted(note):
    """Quoted strings in a note, pairing quote marks left to right (so the closing quote of a short
    literal like '=' never opens the next one). Apostrophes inside words are not quote marks."""
    out = []
    for qc in ("'", '"'):
        marks = [i for i, ch in enumerate(note) if ch == qc
                 and not (0 < i < len(note) - 1 and note[i - 1].isalnum() and note[i + 1].isalnum())]
        for a, b in zip(marks[::2], marks[1::2]):
            if b - a - 1 >= 4:
                out.append(note[a + 1:b])
    return out


def pieces(q):
    """The literal parts of a quoted note string (placeholders and ellipses dropped)."""
    return [p.strip() for p in PLACEHOLDER.split(q) if len(p.strip()) >= 4]
DOCADDR = re.compile(r"(?<![0-9A-Za-z_])(?:0x)?(18[0-9a-fA-F]{7})(?![0-9A-Za-z_])")


def manual_entries(names_dir):
    out = []
    for f in sorted(glob.glob(os.path.join(names_dir, "manual_*.json"))):
        for e in json.load(open(f, encoding="utf-8"))["functions"]:
            out.append((os.path.basename(f), e))
    return out


def callees(im, c):
    return [t for _, k, t in c.refs if k == "c" and t in im.by_start]


def fragments(im, c, callers):
    """Chunks that belong to c's function: chained unwind children, and the run of chunks that
    follow it contiguously (MSVC gives shrink-wrapped regions their own .pdata entry) and that
    nothing calls."""
    out = [x for x in im.chunks if x.parent == c.start]
    i = im._starts.index(c.start) if c.start in im._starts else -1
    end = c.end
    while 0 <= i < len(im.chunks) - 1:
        i += 1
        x = im.chunks[i]
        if x.start - end > 16 or x.start in callers or x.leaf:
            break
        out.append(x)
        end = x.end
    return out


def strings_of(im, c, depth=2, callers=None):
    callers = callers or {}
    seen, todo, out = set(), [(c, 0)], []
    for p in callers.get(c.start, ()):
        todo.append((im.by_start[p], depth))
    todo += [(x, 0) for x in fragments(im, c, callers)]
    while todo:
        x, d = todo.pop()
        if x.start in seen:
            continue
        seen.add(x.start)
        out += [t for _, k, t in x.refs if k == "s"]
        if d < depth:
            for t in callees(im, x):
                todo.append((im.by_start[t], d + 1))
                todo += [(f, d + 1) for f in fragments(im, im.by_start[t], callers)]
    return out


def verify(dll, names_dir, docs):
    im = fnmap.load_image(dll)
    vt = im.rtti_vtables()
    vstarts = {v for vs in vt.values() for v in vs}
    res = {"entries": [], "errors": 0, "warnings": 0}
    counts = collections.Counter()
    by_addr = collections.defaultdict(set)
    by_name = collections.defaultdict(set)
    entries = manual_entries(names_dir)
    callers = None
    for fn, e in entries:
        a = int(e["addr"], 16)
        r = im.rva(a)
        kind = e.get("kind", "f")
        name = e["name"]
        by_addr[a].add(name)
        by_name[name].add(a)
        issues = []
        sec = im.section_of(r)
        if sec is None:
            issues.append(("error", "outside image"))
        elif kind == "f":
            if not im.is_code(r):
                issues.append(("error", "f-nocode (%s)" % sec))
            elif r in im.by_start:
                counts["f-start"] += 1
            else:
                c = im.containing(r)
                issues.append(("error", "f-mid: inside %#x+%#x" % (im.va(c.start), r - c.start) if c else "f-nostart: no function starts here"))
        else:
            if im.is_code(r):
                issues.append(("warning", "l-code"))
            else:
                counts["l-data"] += 1
        low = name.lower()
        if ("vftable" in low or "vtbl" in low or low.endswith("::vtable")) and kind != "f":
            near = [v for v in vstarts if 0 <= r - v < 0x1000 and (r - v) % 8 == 0]
            if r in vstarts:
                counts["vtable-ok"] += 1
            elif near:
                counts["vtable-slot"] += 1
            else:
                issues.append(("error", "vtable: not a RTTI vtable"))
        if kind == "f" and r in im.by_start:
            q = quoted(e.get("note", ""))
            q = [s for s in q if not s.startswith("0x") and not re.fullmatch(r"[\w:~]+\(?\)?", s or "") or (s and " " in s)]
            if q:
                if callers is None:
                    callers = collections.defaultdict(set)
                    for x in im.chunks:
                        for _, k, t in x.refs:
                            if k == "c" and t in im.by_start:
                                callers[t].add(x.start)
                strs = strings_of(im, im.by_start[r], callers=callers)
                missing = [s for s in q if pieces(s) and not any(max(pieces(s), key=len) in t for t in strs)]
                q = [s for s in q if pieces(s)]
                if q and missing and len(missing) == len(q):
                    issues.append(("warning", "evidence: %s not referenced by the function or its callees" % missing[0][:60]))
                elif q:
                    counts["evidence-ok"] += 1
        for sev, msg in issues:
            res[sev + "s"] += 1
        res["entries"].append({"file": fn, "addr": e["addr"], "name": name, "kind": kind,
                               "issues": [sev + ": " + msg for sev, msg in issues]})
    dups = []
    for a, ns in by_addr.items():
        if len(ns) > 1:
            dups.append(("error", "dup-addr %#x: %s" % (a, " | ".join(sorted(ns)))))
    for n, as_ in by_name.items():
        if len(as_) > 1:
            dups.append(("warning", "dup-name %s at %s" % (n, ", ".join("%#x" % x for x in sorted(as_)))))
    for sev, msg in dups:
        res[sev + "s"] += 1
    res["global"] = [sev + ": " + msg for sev, msg in dups]
    # docs
    doc = collections.Counter()
    bad_doc = []
    for p in docs:
        for ln, line in enumerate(open(p, encoding="utf-8"), 1):
            for m in DOCADDR.finditer(line):
                a = int(m.group(1), 16)
                if a == im.base:
                    continue
                r = im.rva(a)
                sec = im.section_of(r)
                if sec is None:
                    bad_doc.append("%s:%d %s outside image" % (os.path.relpath(p, paths.REPO), ln, m.group(0)))
                    doc["outside"] += 1
                elif im.is_code(r):
                    doc["code-start" if r in im.by_start else ("code-inside" if im.containing(r) else "code-nofn")] += 1
                else:
                    doc["data:" + sec] += 1
    res["docs"] = {"counts": dict(doc), "bad": bad_doc}
    res["errors"] += len(bad_doc)
    res["counts"] = dict(counts)
    res["n"] = len(entries)
    res["dll"] = os.path.basename(dll)
    res["sha256"] = im.sha256
    return res


def write_report(res, path):
    L = ["# Address verification", "",
         "Generated by `tools/re/verify_names.py` against `%s` (sha256 %s…). Rerun after adding names." % (res["dll"], res["sha256"][:16]), "",
         "- %d hand-kept entries: %d errors, %d warnings" % (res["n"], res["errors"], res["warnings"]),
         "- " + ", ".join("%s %d" % kv for kv in sorted(res["counts"].items())),
         "- doc citations: " + ", ".join("%s %d" % kv for kv in sorted(res["docs"]["counts"].items())), ""]
    probs = [e for e in res["entries"] if e["issues"]]
    if probs or res["global"] or res["docs"]["bad"]:
        L += ["## Findings", "", "| file | address | name | issue |", "|---|---|---|---|"]
        for e in probs:
            for i in e["issues"]:
                L.append("| %s | `%s` | `%s` | %s |" % (e["file"], e["addr"], e["name"], i.replace("|", "\\|")))
        for g in res["global"]:
            L.append("| | | | %s |" % g.replace("|", "\\|"))
        for b in res["docs"]["bad"]:
            L.append("| docs | | | %s |" % b)
    else:
        L += ["No findings."]
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dll", default="hammer")
    ap.add_argument("--names", default=paths.NAMES)
    ap.add_argument("--report")
    ap.add_argument("--json")
    args = ap.parse_args()
    docs = sorted(glob.glob(os.path.join(paths.REPO, "docs", "*.md")) + glob.glob(os.path.join(paths.REPO, "docs", "re", "*.md")))
    docs = [d for d in docs if os.path.basename(d) not in ("ADDRESSES.md", "VERIFY.md")]
    res = verify(paths.binary(args.dll), args.names, docs)
    print("%d entries: %d errors, %d warnings; %s" % (res["n"], res["errors"], res["warnings"], res["counts"]))
    print("docs:", res["docs"]["counts"])
    for e in res["entries"]:
        for i in e["issues"]:
            print("  %s %s %s: %s" % (e["file"], e["addr"], e["name"], i))
    for g in res["global"] + res["docs"]["bad"]:
        print("  " + g)
    if args.report:
        write_report(res, args.report)
    if args.json:
        json.dump(res, open(args.json, "w"), indent=1)
    sys.exit(1 if res["errors"] else 0)


if __name__ == "__main__":
    main()

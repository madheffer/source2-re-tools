"""reconcile.py -- give every hand-kept address one name across tools/re/names/manual_*.json.

    python reconcile.py [--skip manual_mesh.json ...]

manual_00_resolved.json is the authority: for each of its addresses, every other manual file that
names the same address gets the resolved name (its own note stays, since it is that area's evidence).
Run verify_names.py afterwards: a remaining dup-addr means a conflict that needs a decision recorded in
manual_00_resolved.json. File format is kept (1-space indent, line endings as found).
"""
import argparse
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    raw = open(path, "rb").read()
    return json.loads(raw.decode("utf-8-sig")), b"\r\n" in raw


def save(path, data, crlf):
    text = json.dumps(data, indent=1, ensure_ascii=False)
    if crlf:
        text = text.replace("\n", "\r\n")
    open(path, "wb").write((text + ("\r\n" if crlf else "\n")).encode("utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip", nargs="*", default=[])
    a = ap.parse_args()
    resolved, _ = load(os.path.join(HERE, "manual_00_resolved.json"))
    canon = {int(e["addr"], 16): e["name"] for e in resolved["functions"]}
    changed = 0
    for f in sorted(glob.glob(os.path.join(HERE, "manual_*.json"))):
        base = os.path.basename(f)
        if base == "manual_00_resolved.json" or base in a.skip:
            continue
        data, crlf = load(f)
        n = 0
        for e in data["functions"]:
            want = canon.get(int(e["addr"], 16))
            if want and e["name"] != want:
                print("  %s %s: %s -> %s" % (base, e["addr"], e["name"], want))
                e["name"] = want
                n += 1
        if n:
            save(f, data, crlf)
            changed += n
    print("%d names changed" % changed)


if __name__ == "__main__":
    main()

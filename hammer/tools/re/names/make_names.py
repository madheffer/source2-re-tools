"""make_names.py [--build 20261112] -- merge every name source for hammer.dll into one list.

Sources, strongest first (a stronger source's name wins at the same address):
  manual.json        names established by reading (this directory; hand-kept, with notes)
  bindings           docs/data/bindings.json: bind-target command handlers  (Class::Cmd_<Command>)
                     and the descriptor initializers                       (Class::RegisterBindTarget)
  harvest            hammer_<build>.json from harvest_names.py (asserts, strings, RTTI slots)
  vtables            out/inv_hammer.json RTTI: Class::vftable (+ _at_<objoff> for secondary)

Writes:
  hammer_<build>.merged.json   [{addr, kind, name, source, note}]
  hammer_<build>.apply.tsv     for tools/ghidra_scripts/ApplyNamesNs.java
"""
import argparse, collections, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RE = os.path.dirname(HERE)

ap = argparse.ArgumentParser()
ap.add_argument("--build", default="20261112")
a = ap.parse_args()

names = {}   # addr -> (rank, kind, name, source, note)


def put(addr, kind, name, source, rank, note=""):
    addr = int(addr, 16) if isinstance(addr, str) else addr
    cur = names.get(addr)
    if cur is None or rank < cur[0]:
        names[addr] = (rank, kind, name, source, note)


def clean(n):
    n = re.sub(r"[^A-Za-z0-9_:~<>,]", "_", n)
    return n


# manual
import glob
for man in sorted(glob.glob(os.path.join(HERE, "manual*.json"))):
    area = os.path.splitext(os.path.basename(man))[0]
    for e in json.load(open(man, encoding="utf-8"))["functions"]:
        put(e["addr"], e.get("kind", "f"), e["name"], area, 0, e.get("note", ""))

# bindings
b = json.load(open(os.path.join(REPO, "docs", "data", "bindings.json")))
# entry + 0x40 + 0x40*phase (docs/re/APP.md §5 Dispatch): 0 begin, 1 drag-start, 2 drag-move,
# 3 held/autorepeat, 4 frame, 5 execute, 6 end, 7 cancel
SLOT = {"0x40": "CmdBegin", "0x80": "CmdDragStart", "0xc0": "CmdDrag", "0x100": "CmdHeld", "0x140": "CmdFrame",
        "0x180": "Cmd", "0x1c0": "CmdEnd", "0x200": "CmdCancel"}
byfn = collections.defaultdict(list)
for d in b["descriptors"]:
    cls = d["class"] or "BindTarget_" + d["init"][2:]
    put(d["init"], "f", f"{cls}::RegisterBindTarget_part", "bindings", 1,
        f"static init of the {d['context']} bind-target descriptor ({len(d['commands'])} commands)")
    for c in d["commands"]:
        for cb in c["callbacks"]:
            byfn[cb["fn"]].append((cls, SLOT.get(cb["slot"], "CmdCb"), c["command"], d["context"]))
for fn, uses in byfn.items():
    cls, kind, cmd, ctx = uses[0]
    nm = f"{cls}::{kind}_{cmd}"
    if len({u[2] for u in uses}) > 1:
        nm += "_etc"
    note = "bound to " + ", ".join(sorted({f"{u[3]}/{u[2]}({u[1]})" for u in uses}))[:900]
    put(fn, "f", clean(nm), "bindings", 1, note)
for addr, nm in {"0x180098160": "MurmurHash2_Bind (name, len, seed 0x31415926)",
                 "0x1800ba840": "std_function_Swap"}.items():
    put(addr, "f", nm.split(" ")[0], "bindings", 1, nm)

# harvest
h = json.load(open(os.path.join(HERE, f"hammer_{a.build}.json")))
RANK = {"export": 1, "assert": 2, "qualified": 3, "scope": 3, "log": 4, "inlined": 5, "rtti": 6}
for e in h["functions"]:
    put(e["addr"], "f", clean(e["name"]), "harvest:" + e["source"], RANK.get(e["source"], 7),
        "; ".join(e.get("evidence", []))[:300] if isinstance(e.get("evidence"), list) else str(e.get("evidence", ""))[:300])

# vtables
inv = json.load(open(os.path.join(RE, "out", "inv_hammer.json")))
for cls, c in inv["rtti"].items():
    if "?$" in cls:
        continue
    for v in c["vtables"]:
        suffix = "" if v["objoff"] == 0 else f"_at_{v['objoff']:x}"
        put(v["addr"], "l", clean(f"{cls}::vftable{suffix}"), "rtti", 2,
            f"{v['slots']} slots; bases: {', '.join(c['bases'])[:400]}")

out = [{"addr": hex(k), "kind": v[1], "name": v[2], "source": v[3], "note": v[4]} for k, v in sorted(names.items())]
json.dump(out, open(os.path.join(HERE, f"hammer_{a.build}.merged.json"), "w"), indent=0)
with open(os.path.join(HERE, f"hammer_{a.build}.apply.tsv"), "w", encoding="utf-8") as f:
    for e in out:
        f.write(f"{e['addr'][2:]}\t{e['kind']}\t{e['name']}\t{e['note'].replace(chr(9), ' ').replace(chr(10), ' ')}\n")
print(len(out), collections.Counter(e["source"].split(":")[0] for e in out))

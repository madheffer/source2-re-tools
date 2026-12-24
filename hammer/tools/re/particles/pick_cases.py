"""A small vectors file for the tests out of a large one of op2_emu.py or a fields_*_emu.py: the first cases of each class up to its
share of the size, the particles' values in nine digits (a float32's own).

    python pick_cases.py <in.json> <out.json> <bytes>"""
import json, sys
from pick_cases_text import short, size as length

src, out, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
cases = json.load(open(src)); names = list(dict.fromkeys(c["cls"] for c in cases)); keep = []
for n in names:
    left = size / len(names)
    for c in cases:
        if c["cls"] != n: continue
        short(c)
        idle = "hit" in c and 1 in c["outs"] and all(v == [0] for v in c["res"][c["outs"].index(1)])  # no box at the height: one is enough
        text = length(c)
        if text > min(left, 12000) or idle and any(k["cls"] == n for k in keep): continue
        keep.append(c); left -= text
json.dump(keep, open(out, "w"), separators=(",", ":")); print({n: sum(c["cls"] == n for c in keep) for n in names})

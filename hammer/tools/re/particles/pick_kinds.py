"""More cases of some classes for a small vectors file (pick_cases.py), each of another kind: the classes' cases in it are replaced by the
shortest one of every kind found.

    python pick_kinds.py <in.json> <small.json> <class=count,class=count..>"""
import json, sys
from pick_cases_text import short, size

def path_kind(c):
    p, f = c["f"]["m_PathParams"], c["f"]; reach = p["m_nEndControlPointNumber"] - p["m_nStartControlPointNumber"]; kept = [r[0][0] < 3e38 for r in c["state"]["saved"]]
    return f["m_bCPPairs"], min(max(reach, 0), 2) if f["m_bCPPairs"] else 0, all(kept) + any(kept), p["m_nMidControlPointNumber"] >= 0, p["m_nBulgeControl"] if p["m_flBulge"] else -1
def cull_kind(c):
    h, f = c["hit"], c["f"]; dead = len([p for p in c["killed"] if p < c["n"]])
    return f["m_bCullOutside"], f["m_bBoundBox"], f["m_bUseBones"], (h["rec"] or {}).get("kind", -1), "up" in h, h.get("own", True), (dead > 0) + (dead == c["n"])
KIND = {"LockToSavedSequentialPath": path_kind, "ModelCull": cull_kind}
pairs = lambda k: {(i, k[i], j, k[j]) for i in range(len(k)) for j in range(i)}
def spread(best, n):
    """The n kinds that together show most pairs of properties, the shorter case first."""
    seen, out = set(), []
    while best and len(out) < n: k = max(best, key=lambda k: (len(pairs(k) - seen), -size(best[k]))); out.append(best.pop(k)); seen |= pairs(k)
    return out


if __name__ == "__main__":
    small = json.load(open(sys.argv[2])); cases = json.load(open(sys.argv[1])); want = {k: int(v) for k, v in (x.split("=") for x in sys.argv[3].split(","))}
    for cls, n in want.items():
        best = {}
        for c in cases:
            if c["cls"] == cls: k = KIND[cls](c); short(c); best[k] = min(best.get(k, c), c, key=size)
        kinds = len(best); keep = spread(best, n); at = next(i for i, c in enumerate(small) if c["cls"] == cls)
        small = small[:at] + keep + [c for c in small[at:] if c["cls"] != cls]; print(cls, kinds, "kinds", *sorted(KIND[cls](c) for c in keep), sum(map(size, keep)), sep="\n  ")
    json.dump(small, open(sys.argv[2], "w"), separators=(",", ":"))

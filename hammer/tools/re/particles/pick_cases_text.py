"""Shared by pick_cases.py and pick_kinds.py: a case's values in nine digits (a float32's own) and its length."""
import json

rounded = lambda v: [rounded(x) for x in v] if isinstance(v, list) else float("%.9g" % v) if isinstance(v, float) else v
def short(c):
    for bank in ("cur", "init"):
        if bank in c: c[bank] = {a: rounded(v) for a, v in c[bank].items()}
size = lambda c: len(json.dumps(c, separators=(",", ":")))

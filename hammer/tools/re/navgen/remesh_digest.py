"""Pack remesh_emu.py results into test vectors: each case's input with FNV-1a digests (32-bit, over little-endian
float32 / int32 bytes) of every array, so the vectors stay small. Feature tables digest their slot words and keys.

    python remesh_digest.py <cases.json> <emu-out.json> <vectors.json>

A remesh result (remesh_emu.py remesh) keeps its four stats as they are; its positions digest as float32, its records
(triangle and the weights' bits, signed) as int32.
"""
import json, struct, sys


def fnv(vals, fmt):
    h = 0x811c9dc5
    for b in struct.pack("<%d%s" % (len(vals), fmt), *vals):
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return h


def dig(x):
    if isinstance(x, dict):
        return {k: dig(v) for k, v in x.items()}
    if isinstance(x, list) and x and isinstance(x[0], list):
        flat = [y for r in x for y in r]
        return [len(x), fnv(flat, "f" if any(isinstance(y, float) for y in flat) else "i")]
    if isinstance(x, list):
        fmt = "f" if any(isinstance(y, float) for y in x) else "i"
        return [len(x), fnv(x, fmt)]
    return x


if __name__ == "__main__":
    cases, outs = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    res = []
    for c, o in zip(cases, outs):
        d = {k: (v if k == "stats" else dig(v)) for k, v in o.items() if k != "components"}
        if "components" in o:
            d["components"] = [{k: dig(v) for k, v in p.items()} for p in o["components"]]
        res.append({"case": c, "out": d})
    json.dump(res, open(sys.argv[3], "w"), separators=(",", ":"))

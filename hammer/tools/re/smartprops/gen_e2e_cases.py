"""gen_e2e_cases.py -- the cases of sp_e2e.py / sp-e2e.test.ts: every vsmart the zoo maps (smartprop_zoo, cache_zoo,
train_zoo; content/csgo/maps/editor/zoo) name, each at a fixed transform (position and yaw from the case index) over a
ground plane 16 units below it, with experimental nodes on.

    python gen_e2e_cases.py <zoo map dir> <out cases.json>
"""
import json
import math
import re
import struct
import sys


def f32bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def main(zoo, out):
    names = set()
    for m in ("smartprop_zoo", "cache_zoo", "train_zoo"):
        data = open("%s/%s.vmap" % (zoo, m), "rb").read()
        names |= set(x.decode().lower() for x in re.findall(rb"[-a-zA-Z0-9_/.]+[.]vsmart", data))
    cases = []
    for k, n in enumerate(sorted(names)):
        yaw = (k * 37 % 360) * math.pi / 180
        pos = [k * 13.5 - 900, (k * 7) % 211 - 100.25, 32 + (k % 5)]
        cases.append({"vsmart": n, "transform": [f32bits(v) for v in pos + [1, 0, 0, math.sin(yaw / 2), math.cos(yaw / 2)]],
                      "tint": 0xffffffff, "editor": True, "trace": {"z": pos[2] - 16}})
    json.dump({"cases": cases}, open(out, "w"), indent=0)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

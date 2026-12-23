"""Run vf 0xf0 (the attributes it writes) of every C_INIT_ class of particles 20261124 in unicorn over random attribute and
bool fields; the vtables come from the dll's RTTI, the field offsets from a schema dump. Writes [class, fields, mask]
for init-writes.test.ts.

    python ../schema_dump.py <particles_20261124.dll> --out <schema.json>
    python init_writes_emu.py <schema.json> <out.json> [cases per class with fields]
"""
import json, random, re, struct, sys
from emu_base import *

OBJ, OUT = HEAP + 0x40_0000, HEAP + 0x41_0000
R = random.Random(20261223)


def vtables():
    """Class name -> its first vtable (complete object locators: signature 1, own rva at +0x14)."""
    d, cols, out = bytes(img), {}, {}
    for m in re.finditer(rb"\x01\x00\x00\x00", d):
        c = m.start()
        if c % 4 or c + 24 > len(d) or struct.unpack_from("<I", d, c + 20)[0] != c or struct.unpack_from("<I", d, c + 4)[0]: continue
        td = struct.unpack_from("<I", d, c + 12)[0]
        cols[PB + c] = d[td + 16:d.find(b"\0", td + 16)].decode("latin1")
    for q in range(0, len(d) - 8, 8):
        n = cols.get(struct.unpack_from("<Q", d, q)[0])
        if n: out.setdefault(n[4:-2], PB + q + 8)
    return out


if __name__ == "__main__":
    classes = {c["name"]: c for l in json.load(open(sys.argv[1]))["libs"] for c in l["classes"]}
    n, vts, out = int(sys.argv[3]) if len(sys.argv) > 3 else 40, vtables(), []
    for name in sorted(c for c in classes if c.startswith("C_INIT_") and c in vts):
        fields = [f for f in classes[name]["fields"] if f["type"] in ("ParticleAttributeIndex_t", "bool") or f["name"] == "m_vecOffset"]
        seen = set()
        for _ in range(n if fields else 1):
            u.mem_write(OBJ, bytes(0x2000)); u.mem_write(OBJ, struct.pack("<Q", vts[name])); k = {}
            for f in fields:
                at = OBJ + f["offset"]
                if f["type"] == "bool": v = R.random() < 0.5; u.mem_write(at, bytes([v]))
                elif f["type"] == "Vector": v = [R.choice([0, 0, 0, 5]) for _ in range(3)]; put(at, v)
                else: v = R.choice([-1, 0, 0, 2, 3, 5, 6, 0x13, 21, 34, 43]); u.mem_write(at, struct.pack("<i", v))
                k[f["name"]] = v
            call(struct.unpack("<Q", u.mem_read(vts[name] + 0xf0, 8))[0], OBJ, OUT)
            row = [name, k, str(struct.unpack("<Q", u.mem_read(OUT, 8))[0])]
            if json.dumps(row) not in seen: seen.add(json.dumps(row)); out.append(row)
    json.dump(out, open(sys.argv[2], "w"), separators=(",", ":")); print(len(out), "cases,", len({r[0] for r in out}), "classes")

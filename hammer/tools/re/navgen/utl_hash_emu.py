"""hammer.dll 20261112's CUtlHashtable<int64> insert 0x180d3fb80 (the remesher's edge sets) in unicorn: random edge keys
inserted in order, the slot words and keys after each case. The expected outputs of
web/src/lib/navgen/remesh/utl-hashtable.ts (utl-hashtable.vectors.json).

    python utl_hash_emu.py <out.json>
Table header: +0 allocation count, +4 allocation flags, +8 slots, +0x10 used, +0x14 size, +0x18 min size 32,
+0x1c locked. The hash is the inlined splitmix64 fold (splitmix.ts).
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402

INSERT = 0x180d3fb80
M = (1 << 64) - 1
R = random.Random(7)


def hash64(k):
    x = (k + 0x9e3779b97f4a7c15) & M
    x = ((x ^ (x >> 30)) * 0xbf58476d1ce4e5b9) & M
    x = ((x ^ (x >> 27)) * 0x94d049bb133111eb) & M
    return ((x >> 31) ^ x) & 0xffffffff


def case(e):
    n = R.choice([1, 5, 20, 60, 200, 700])
    span = R.choice([4, 30, 1000])
    keys = []
    for _ in range(n):
        a, b = R.randrange(span), R.randrange(span)
        keys.append([max(a, b), min(a, b)])
    T = e.put(struct.pack("<IIQiiiI", 0, 0, 0, 0, 0, 32, 0))
    K = e.put(bytes(8))
    for lo, hi in keys:
        k = lo | (hi << 32)
        e.u.mem_write(K, struct.pack("<Q", k))
        e.call(INSERT, T, K, hash64(k), 0)
    _, fl, mem, used, size = struct.unpack("<IIQii", bytes(e.u.mem_read(T, 0x18)))
    slots = [list(struct.unpack("<iiii", bytes(e.u.mem_read(mem + 16 * i, 16)))) for i in range(size)] if size else []
    return {"keys": keys, "used": used, "size": size, "slots": [[s[0], s[2], s[3]] for s in slots]}


if __name__ == "__main__":
    e = weld_emu.Emu()
    out = [case(e) for _ in range(60)]
    json.dump(out, open(sys.argv[1], "w"))
    print(len(out), sum(len(c["keys"]) for c in out))

"""projection_emu.py -- the multisampled world trace 0x18092f9f0 of hammer.dll 20261112 under unicorn, for the bit-exact
vectors of web/src/features/mesh-projection/env-trace.test.ts (docs/re/MESH_PROJECTION.md §5).

    python projection_emu.py <out.json> [cases] [seed]

The environments are build_emu.py's (built by the dll); 0x18092f9f0(env - 0x2bd0, dir, start, 1, 0.0625, 0x4000000, cull,
results) runs with hammer_world_trace_multisample = 1. Out per ray: the hit count (0x18092d740) and hit 0 (0x18092d770:
normal at +0, t at +0x10) as float bits. V_qsort is the CRT's (web/src/lib/mesh-import/msvc-qsort.ts), run here in Python.
"""
import json
import os
import random
import struct
import sys

from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8

sys.path.insert(0, os.path.dirname(__file__))
from trace_emu import f32  # noqa: E402
from build_emu import BuildEmu, make_case, rand_tris  # noqa: E402
from packet_emu import targets  # noqa: E402

MULTISAMPLE = 0x1824d3848


def shortsort(a, key):
    hi = len(a) - 1
    while hi > 0:
        m = 0
        for p in range(1, hi + 1):
            if key(a[p]) > key(a[m]):
                m = p
        a[m], a[hi] = a[hi], a[m]
        hi -= 1


def qsort(a, key):
    """UCRT qsort: median of three, runs of up to 8 by shortsort; the smaller side first."""
    n = len(a)
    if n <= 8:
        shortsort(a, key)
        return
    k = lambda i: key(a[i])

    def swap(i, j):
        a[i], a[j] = a[j], a[i]
    mid, lo, hi = n >> 1, 0, n - 1
    if k(lo) > k(mid):
        swap(lo, mid)
    if k(lo) > k(hi):
        swap(lo, hi)
    if k(mid) > k(hi):
        swap(mid, hi)
    lg, hg = lo, hi
    while True:
        if mid > lg:
            while True:
                lg += 1
                if not (lg < mid and k(lg) <= k(mid)):
                    break
        if mid <= lg:
            while True:
                lg += 1
                if not (lg <= hi and k(lg) <= k(mid)):
                    break
        while True:
            hg -= 1
            if not (hg > mid and k(hg) > k(mid)):
                break
        if hg < lg:
            break
        swap(lg, hg)
        if mid == hg:
            mid = lg
    hg += 1
    if mid < hg:
        while True:
            hg -= 1
            if not (hg > mid and k(hg) == k(mid)):
                break
    if mid >= hg:
        while True:
            hg -= 1
            if not (hg > lo and k(hg) == k(mid)):
                break
    for b, e in ((lo, hg + 1), (lg, hi + 1)):
        if e - b > 1:
            part = a[b:e]
            qsort(part, key)
            a[b:e] = part


class ProjectionEmu(BuildEmu):
    def __init__(self):
        super().__init__()
        u = self.u
        import pefile
        from trace_emu import BIN
        pe = pefile.PE(os.path.join(BIN, "hammer_20261112.dll"), fast_load=True)
        pe.parse_data_directories()
        at = [imp.address for d in pe.DIRECTORY_ENTRY_IMPORT for imp in d.imports if imp.name and b"g_flConfigMaxCoord" in imp.name][0]
        base = 0x2_0000_8000
        u.mem_write(base, struct.pack("<f", 16384))
        u.mem_write(at, struct.pack("<Q", base))
        u.mem_write(base + 0x100 + 0x58, b"\1")
        u.mem_write(MULTISAMPLE, struct.pack("<Q", base + 0x100))

    def on_trap(self, u, addr, size, x):
        if "V_qsort" in self.name_at(addr):
            p, n, sz = u.reg_read(UC_X86_REG_RCX), u.reg_read(UC_X86_REG_RDX), u.reg_read(UC_X86_REG_R8)
            rows = [bytes(u.mem_read(p + i * sz, sz)) for i in range(n)]
            qsort(rows, lambda r: struct.unpack_from("<f", r, 0x10)[0])
            u.mem_write(p, b"".join(rows))
        super().on_trap(u, addr, size, x)


def run_case(em, c):
    em.brk = 0x1_0000_0000 + 0x3000
    em.sizes = {}
    ptr, envs, u = {}, c["envs"], em.u
    for i in sorted(range(1, len(envs)), key=lambda i: bool(envs[i]["insts"])) + [0]:
        d = envs[i]
        p = ptr[i] = em.new_env(d["flags"])
        for k, t in enumerate(d["tris"]):
            em.add_tri(p, k, t["p"], t["flags"], 0x1000 * i + k + 1)
        for it in d["insts"]:
            em.add_inst(p, ptr[it["env"]], it["M"])
        em.call_args(0x1813982d0 if d["insts"] else 0x18139aa50, [p])
    c["out"] = []
    for r in c["rays"]:
        s, d, res = em.heap(12), em.heap(12), em.heap(0x60)
        u.mem_write(s, struct.pack("<3f", *r["s"]))
        u.mem_write(d, struct.pack("<3f", *r["d"]))
        em.call_args(0x180927f90, [res])
        em.call_args(0x18092f9f0, [ptr[0] - 0x2bd0, d, s, 1, 0x3d800000, 0x4000000, r["cull"], res])
        n = em.call_args(0x18092d740, [res, 0]) & 0xffffffff
        hit = []
        if n:
            h = em.call_args(0x18092d770, [res, 0, 0])
            hit = list(struct.unpack("<3I4xI", bytes(u.mem_read(h, 20))))
        c["out"].append([n, *hit])


def main():
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 20261224)
    em, cases = ProjectionEmu(), []
    while len(cases) < count:
        c = make_case(rng)
        if rng.random() < 0.5:
            c["envs"][0]["tris"] = rand_tris(rng, 3, [0, 0, 0], 60)
        tris = targets(c)
        if not tris:
            continue
        c["rays"] = []
        for _ in range(6):
            t = rng.choice(tris)
            at = [sum(q[k] for q in t) / 3 for k in range(3)] if rng.random() < 0.7 else [(t[0][k] + t[1][k]) / 2 for k in range(3)]
            d = rng.choice([[0, 0, -1], [0, 0, 1], [1, 0, 0], [0, -1, 0]]) if rng.random() < 0.4 else [rng.gauss(0, 1) for _ in range(3)]
            m = sum(x * x for x in d) ** 0.5
            off = rng.uniform(20, 300)
            c["rays"].append({"s": [f32(at[k] - d[k] / m * off) for k in range(3)], "d": [f32(x * rng.choice([1, 1, 3])) for x in d], "cull": rng.choice([0, 2])})
        run_case(em, c)
        cases.append(c)
    json.dump(cases, open(sys.argv[1], "w"), separators=(",", ":"))
    out = [o for c in cases for o in c["out"]]
    print("cases", count, "rays", len(out), "hit", sum(o[0] > 0 for o in out), "most hits", max(o[0] for o in out))


if __name__ == "__main__":
    main()

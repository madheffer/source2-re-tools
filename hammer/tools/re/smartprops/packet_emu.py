"""packet_emu.py -- the ambient occlusion solver's ray packets in hammer.dll 20261112 under unicorn, for the bit-exact
vectors of web/src/features/smart-props/rt-packet.test.ts (docs/re/SMART_PROPS_HAMMER.md §6.3).

    python packet_emu.py <out.json> [cases] [seed]

The environments are built by the dll itself (build_emu.py). Rays go through the stream as 0x180d3a7c0 sends them: mode
(+0x420) 0, mask (+0x424) 0x8070, 0x18139cd80 per ray, 0x18139d3a0 at the end of a batch; each ray's result is
0x38 bytes (triangle id at +0xc, -1 = open; distance at +0x10). A batch shares its start, as a corner's rays do. Many rays
aim at a triangle's corner or edge, where the shared walk decides.
"""
import json
import random
import struct
import sys

import os
sys.path.insert(0, os.path.dirname(__file__))
from trace_emu import f32  # noqa: E402
from build_emu import BuildEmu, make_case, rand_tris  # noqa: E402

MASK = 0x8070


def targets(c):
    """Every triangle's world corners, one entry per placement."""
    out = []

    def walk(e, M, depth):
        for t in c["envs"][e]["tris"]:
            out.append([[M[r * 4] * p[0] + M[r * 4 + 1] * p[1] + M[r * 4 + 2] * p[2] + M[r * 4 + 3] for r in range(3)] for p in t["p"]])
        for it in c["envs"][e]["insts"]:
            A = it["M"]
            walk(it["env"], [sum(M[r * 4 + k] * A[k * 4 + cc] for k in range(3)) + (M[r * 4 + 3] if cc == 3 else 0) for r in range(3) for cc in range(4)], depth + 1)
    walk(0, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], 0)
    return out


def rays(rng, tris):
    out = []
    for _ in range(rng.randint(8, 14)):
        t0 = rng.choice(tris)
        kind = rng.random()
        w = [rng.random() for _ in range(3)]
        on = [sum(w[k] * t0[k][j] for k in range(3)) / sum(w) for j in range(3)]
        s = [f32(x + (0 if kind < 0.3 else rng.uniform(-80, 80))) for x in on]
        batch = []
        near = rng.random() < 0.6  # rays close together, as neighbours of one octant are
        t = rng.choice(tris)
        for _ in range(rng.choice([1, 2, 4, 4, 4, 7, 16])):
            if not near:
                t = rng.choice(tris)
            a, b, cc = t
            k = rng.random()
            if k < 0.25:
                p = list(a)
            elif k < 0.6:
                u = rng.random()
                p = [a[j] + (b[j] - a[j]) * u for j in range(3)]
            else:
                u, v = rng.random(), rng.random() * 0.5
                p = [a[j] + (b[j] - a[j]) * u + (cc[j] - a[j]) * v for j in range(3)]
            reach = rng.choice([1.0, 1.0, 1.5, 20.0, 0.7])
            e = [f32(s[j] + (p[j] - s[j]) * reach) for j in range(3)]
            if rng.random() < 0.1:
                e[rng.randrange(3)] = s[rng.randrange(3)]
            if rng.random() < 0.1:
                j = rng.randrange(3)
                e[j] = s[j]
            batch.append(e)
        out.append({"s": s, "e": batch})
    return out


def run_case(em, c):
    em.brk = 0x1_0000_0000 + 0x10
    em.sizes = {}
    ptr = {}
    envs = c["envs"]
    order = sorted(range(1, len(envs)), key=lambda i: bool(envs[i]["insts"])) + [0]
    for i in order:
        d = envs[i]
        p = ptr[i] = em.new_env(d["flags"])
        for k, t in enumerate(d["tris"]):
            em.add_tri(p, k, t["p"], t["flags"], 0x1000 * i + k + 1)
        for it in d["insts"]:
            em.add_inst(p, ptr[it["env"]], it["M"])
        em.call_args(0x1813982d0 if d["insts"] else 0x18139aa50, [p])  # as build_emu.py
    u = em.u
    stream = em.heap(0x480)
    keep = em.brk
    for b in c["batches"]:
        em.brk = keep
        u.mem_write(stream, b"\0" * 0x480)
        u.mem_write(stream + 0x420, struct.pack("<II", 0, MASK))
        n = len(b["e"])
        out = em.heap(0x38 * n)
        s, e = em.heap(16), em.heap(16)
        u.mem_write(s, struct.pack("<3f", *b["s"]))
        for k, end in enumerate(b["e"]):
            u.mem_write(e, struct.pack("<3f", *end))
            em.call_args(0x18139cd80, [ptr[0], stream, s, e, out + 0x38 * k])
        em.call_args(0x18139d3a0, [ptr[0], stream])
        b["out"] = []
        for k in range(n):
            r = bytes(u.mem_read(out + 0x38 * k, 0x38))
            b["out"].append([int(struct.unpack_from("<i", r, 0xc)[0] != -1), struct.unpack_from("<I", r, 0x10)[0]])


def main():
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 20261224)
    em = BuildEmu()
    cases, total, hits = [], 0, 0
    while len(cases) < n:
        c = make_case(rng)
        del c["rays"]
        if rng.random() < 0.4:  # the ground plane's triangles are the top environment's own
            c["envs"][0]["tris"] = rand_tris(rng, 2, [0, 0, 0], 60)
        for env in c["envs"]:
            for t in env["tris"]:
                t["flags"] = rng.choice([0, 0, 0, 0, 2, 0x100, 1, 0x40, 0x20])
        tris = targets(c)
        if not tris:
            continue
        c["batches"] = rays(rng, tris)
        run_case(em, c)
        for b in c["batches"]:
            total += len(b["out"])
            hits += sum(o[0] for o in b["out"])
        cases.append(c)
    json.dump(cases, open(sys.argv[1], "w"), separators=(",", ":"))
    print("cases", n, "rays", total, "hits", hits)


if __name__ == "__main__":
    main()

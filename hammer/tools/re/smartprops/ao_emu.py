"""ao_emu.py -- the ambient occlusion solver job 0x180d3a7c0 of hammer.dll 20261112 under unicorn, for the bit-exact
vectors of web/src/features/paint/ao-solver.test.ts (docs/re/PAINT.md "BakeAO", SMART_PROPS_HAMMER.md §6.3).

    python ao_emu.py <trig.json> <out.json> [cases] [seed]

The job: +0 corner count, +8 positions, +0x10 normals (12 bytes each), +0x18 the values out, +0x20 the environment,
+0x28 sqrt samples, +0x2c distance, +0x30 offset. The environments are packet_emu.py's (built by the dll). tier0's
V_sincosf takes an FMA3 path unicorn cannot run: it answers from <trig.json> ({theta bits: [sin bits, cos bits]}, written
by the port's sincosf, which crt-sincosf.ts's own vectors check); the angles depend on the sample count alone.
"""
import json
import os
import random
import struct
import sys

from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_RDX, UC_X86_REG_R8

sys.path.insert(0, os.path.dirname(__file__))
from trace_emu import f32  # noqa: E402
from build_emu import BuildEmu, make_case, rand_tris  # noqa: E402
from packet_emu import targets  # noqa: E402


class AoEmu(BuildEmu):
    def __init__(self, trig):
        super().__init__()
        self.trig = trig

    def on_trap(self, u, addr, size, x):
        if self.name_at(addr).endswith("V_sincosf"):
            bits = u.reg_read(UC_X86_REG_XMM0) & 0xffffffff
            sn, cs = self.trig[str(bits)]
            u.mem_write(u.reg_read(UC_X86_REG_RDX), struct.pack("<I", sn))
            u.mem_write(u.reg_read(UC_X86_REG_R8), struct.pack("<I", cs))
        super().on_trap(u, addr, size, x)


def run_case(em, c):
    em.brk = 0x1_0000_0000 + 0x10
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
    n = len(c["p"])
    pos, nrm, out, job = em.heap(12 * n), em.heap(12 * n), em.heap(4 * n), em.heap(0x40)
    for k in range(n):
        u.mem_write(pos + 12 * k, struct.pack("<3f", *c["p"][k]))
        u.mem_write(nrm + 12 * k, struct.pack("<3f", *c["n"][k]))
    u.mem_write(job, struct.pack("<iiQQQQiff", n, 0, pos, nrm, out, ptr[0], c["N"], c["distance"], c["offset"]))
    em.call_args(0x180d3a7c0, [job])
    c["out"] = list(struct.unpack("<%dI" % n, bytes(u.mem_read(out, 4 * n))))


def main():
    trig = json.load(open(sys.argv[1]))
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 20261224)
    em = AoEmu(trig)
    cases = []
    while len(cases) < count:
        c = make_case(rng)
        del c["rays"]
        if rng.random() < 0.5:
            c["envs"][0]["tris"] = rand_tris(rng, 2, [0, 0, 0], 60)
        for env in c["envs"]:
            for t in env["tris"]:
                t["flags"] = rng.choice([0, 0, 0, 0, 2, 0x40])
        tris = targets(c)
        if not tris:
            continue
        c["N"] = rng.choice([1, 2, 3, 4, 5, 8, 16])
        c["distance"], c["offset"] = f32(rng.choice([16, 64, 256, 1024])), f32(rng.choice([0.01, 0.1, 1, 0]))
        c["p"], c["n"] = [], []
        for _ in range(4):
            t = rng.choice(tris)
            c["p"].append([f32(sum(q[k] for q in t) / 3 + (rng.uniform(-40, 40) if rng.random() < 0.6 else 0)) if rng.random() < 0.8 else f32(t[0][k]) for k in range(3)])
            v = [rng.gauss(0, 1) for _ in range(3)] if rng.random() < 0.6 else rng.choice([[0, 0, 1], [0, 0, -1], [1, 0, 0], [0, -1, 0]])
            m = sum(x * x for x in v) ** 0.5
            c["n"].append([f32(x / m) for x in v])
        run_case(em, c)
        cases.append(c)
    json.dump(cases, open(sys.argv[2], "w"), separators=(",", ":"))
    vals = [struct.unpack("<f", struct.pack("<I", x))[0] for c in cases for x in c["out"]]
    print("cases", count, "corners", len(vals), "open", sum(v == 1 for v in vals), "partly", sum(0 < v < 1 for v in vals))


if __name__ == "__main__":
    main()

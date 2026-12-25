"""trace_all_emu.py -- the trace a light rig's map gives the particles, 0x18005f550 of toolscenenodes.dll 20261124, under
unicorn, for the bit-exact vectors of web/src/features/smart-props/rt-trace-all.test.ts (docs/re/PET_LIGHTING.md §7).

    python trace_all_emu.py <out.json> [cases] [seed]

The environments are built by hammer.dll's code (build_emu.py; the two DLLs share the class and its layout); the heap is then
copied to an emulator of toolscenenodes.dll, where the trace runs with the node's map answering the environment itself
(0x18025a990 patched to return its argument, 0x18025f7a0 to return). Out per ray: every hit as [t, normal] float bits, in the
order of the list. V_qsort is the CRT's (projection_emu.py's qsort).
"""
import json
import os
import random
import struct
import sys

import pefile
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_GS_BASE

sys.path.insert(0, os.path.dirname(__file__))
from trace_emu import BIN, DONE, HEAP, HEAP_SZ, STACK, STACK_SZ, TRAP, f32, native_estimates  # noqa: E402
from build_emu import BuildEmu, make_case, rand_tris  # noqa: E402
from packet_emu import targets  # noqa: E402
from projection_emu import qsort  # noqa: E402


class ToolEmu(BuildEmu):
    """toolscenenodes.dll with BuildEmu's import stubs."""

    def __init__(self):
        pe = pefile.PE(os.path.join(BIN, "toolscenenodes_20261124.dll"))
        base, img = pe.OPTIONAL_HEADER.ImageBase, pe.get_memory_mapped_image()
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        u.mem_map(base, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL)
        u.mem_write(base, img)
        for a, n in ((STACK, STACK_SZ), (HEAP, HEAP_SZ), (TRAP, 0x10000), (DONE, 0x1000), (0x7ffe_0000, 0x1000), (0x2_0000_0000, 0x1000)):
            u.mem_map(a, n)
        u.mem_write(TRAP, b"\xf4" * 0x10000)
        u.mem_write(DONE, b"\xf4")
        u.mem_write(0x7ffe_0000 + 8, struct.pack("<QQ", STACK + STACK_SZ, STACK))
        u.reg_write(UC_X86_REG_GS_BASE, 0x7ffe_0000)
        self.traps, self.extra, self.sizes = [], [], {}
        for d in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in d.imports:
                u.mem_write(imp.address, struct.pack("<Q", TRAP + len(self.traps) * 4))
                self.traps.append(d.dll.decode() + "!" + (imp.name.decode() if imp.name else "#%d" % imp.ordinal))
                if imp.name == b"g_pMemAlloc":
                    u.mem_write(imp.address, struct.pack("<Q", 0x2_0000_0030))
        for k in range(64):
            u.mem_write(0x2_0000_0100 + 8 * k, struct.pack("<Q", self.trap("mem%d" % k)))
        u.mem_write(0x2_0000_0010, struct.pack("<Q", 0x2_0000_0100))
        u.mem_write(0x2_0000_0030, struct.pack("<Q", 0x2_0000_0010))
        u.hook_add(UC_HOOK_CODE, self.on_trap, begin=TRAP, end=TRAP + 0x10000 - 1)
        u.mem_write(0x18025f7a0, b"\xc3")
        u.mem_write(0x18025a990, b"\x48\x89\xc8\xc3")  # mov rax, rcx; ret
        native_estimates(u, img, base, 0x18072b000, 0x180741000)

    def on_trap(self, u, addr, size, x):
        if "V_qsort" in self.name_at(addr):
            p, n, sz = u.reg_read(UC_X86_REG_RCX), u.reg_read(UC_X86_REG_RDX), u.reg_read(UC_X86_REG_R8)
            rows = [bytes(u.mem_read(p + i * sz, sz)) for i in range(n)]
            qsort(rows, lambda r: struct.unpack_from("<f", r, 0x10)[0])
            u.mem_write(p, b"".join(rows))
        super().on_trap(u, addr, size, x)


def run_case(em, tool, c):
    em.brk = HEAP + 0x3000
    em.sizes = {}
    ptr, envs = {}, c["envs"]
    for i in sorted(range(1, len(envs)), key=lambda i: bool(envs[i]["insts"])) + [0]:
        d = envs[i]
        p = ptr[i] = em.new_env(d["flags"])
        for k, t in enumerate(d["tris"]):
            em.add_tri(p, k, t["p"], t["flags"], 0x1000 * i + k + 1)
        for it in d["insts"]:
            em.add_inst(p, ptr[it["env"]], it["M"])
        em.call_args(0x1813982d0 if d["insts"] else 0x18139aa50, [p])
    tool.u.mem_write(HEAP, bytes(em.u.mem_read(HEAP, em.brk - HEAP + 0x1000)))
    keep, u = em.brk + 0x1000, tool.u
    c["out"] = []
    for r in c["rays"]:
        tool.brk = keep
        node, s, d, out = tool.heap(0xa0), tool.heap(12), tool.heap(12), tool.heap(0x20)
        u.mem_write(node + 0x90, struct.pack("<Q", ptr[0]))
        u.mem_write(s, struct.pack("<3f", *r["s"]))
        u.mem_write(d, struct.pack("<3f", *r["d"]))
        n = tool.call_args(0x18005f550, [node, s, d, out, -1]) & 0xffffffff
        rows = tool.q(out + 8)
        assert n == tool.i32(out)
        c["out"].append([list(struct.unpack("<I12x3I", bytes(u.mem_read(rows + 0x50 * i, 0x1c)))) for i in range(n)])


def main():
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 20261225)
    em, tool, cases = BuildEmu(), ToolEmu(), []
    while len(cases) < count:
        c = make_case(rng)
        if rng.random() < 0.5:
            c["envs"][0]["tris"] = rand_tris(rng, rng.choice([3, 20]), [0, 0, 0], 60)
        for env in c["envs"]:
            if rng.random() < 0.6:
                env["flags"] = 0
            for t in list(env["tris"]):
                if rng.random() < 0.3:  # the same triangle facing the other way: an equal distance, another normal
                    env["tris"].append({"p": [t["p"][0], t["p"][2], t["p"][1]], "flags": 0})
        tris = targets(c)
        if not tris:
            continue
        c["rays"] = []
        for _ in range(5):
            t = rng.choice(tris)
            at = [sum(q[k] for q in t) / 3 for k in range(3)] if rng.random() < 0.7 else [(t[0][k] + t[1][k]) / 2 for k in range(3)]
            d = rng.choice([[0, 0, -1], [0, 0, 1], [1, 0, 0], [0, -1, 0]]) if rng.random() < 0.4 else [rng.gauss(0, 1) for _ in range(3)]
            m = sum(x * x for x in d) ** 0.5
            off = rng.uniform(20, 300)
            c["rays"].append({"s": [f32(at[k] - d[k] / m * off) for k in range(3)], "d": [f32(x / m) for x in d]})
        run_case(em, tool, c)
        cases.append(c)
    json.dump(cases, open(sys.argv[1], "w"), separators=(",", ":"))
    out = [o for c in cases for o in c["out"]]
    ties = sum(1 for o in out if len(o) > 1 and o[0][0] == o[1][0] and o[0] != o[1])
    print("cases", count, "rays", len(out), "hit", sum(len(o) > 0 for o in out), "most hits", max(map(len, out)), "first two equal, other normal", ties)


if __name__ == "__main__":
    main()

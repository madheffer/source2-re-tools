"""The remesher's core 0x180d5dee0 (hammer.dll 20261112) stage by stage: runs 0x180d5f380 through remesh_emu.py and
dumps the half-edge mesh (0x180d5dee0's rbp - 0x10) when each pass returns, so every pass can be checked alone.

    python remesh_core_emu.py <cases.json> <out.json>
out: per case {"stages": [[name, mesh] …] (one list over every component in order), "out": remesh_emu's result}

Mesh (0x120 bytes): +0x00 the default payloads new elements take (vertex 0x4c bytes, half-edge 6 at +0x4c, face 16 at
+0x54); three slot maps (vertices +0x68, half-edges +0xa0, faces +0xd8), each a dense element vector (count +0, memory
+8) whose elements end in their handle-table index, the handle table (count +0x18, memory +0x20; 0x18-byte entries:
dense index, or −1 when free; the id: index | generation << 22; the owning map), and the free list (head +0x30, tail
+0x34); the delete count +0x110. A handle is 16 bytes: the id, 4 unused bytes, the map's address. Dumped: the header
words, per map the elements (handles as ids, unused words left out), the table [dense index, id] and [head, tail].
"""
import json, struct, sys
import remesh_emu
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RDX, UC_X86_REG_R9, UC_X86_REG_RBP

# return addresses in 0x180d5dee0 → the pass that just returned
HOOKS = {0x180d5e11c: "build", 0x180d5e131: "classify", 0x180d5e13d: "features", 0x180d5e150: "p47c50",
         0x180d5e163: "p597b0", 0x180d5e173: "p4a110", 0x180d5e186: "p52c10", 0x180d5e336: "split",
         0x180d5e412: "collapse", 0x180d5e4c9: "flip", 0x180d5e53d: "smooth", 0x180d5e6f2: "finish"}
# element size, handle offsets, the other u32 words kept
MAPS = [("v", 0x68, 0x68, [0x00], list(range(0x10, 0x5c, 4)) + [0x60]),
        ("h", 0xa0, 0x50, [0x00, 0x10, 0x20, 0x30], [0x40, 0x44, 0x48]),
        ("f", 0xd8, 0x28, [0x00], [0x10, 0x14, 0x18, 0x1c, 0x20])]


class Core(remesh_emu.Emu):
    def __init__(self):
        super().__init__()
        self.stages = []
        self.trace = []
        for a in HOOKS:
            self.e.u.hook_add(UC_HOOK_CODE, self.hook, begin=a, end=a)
        # the split calls 0x180d5c880 (h id at [r9]) and their results (al after the call in 0x180d69900)
        self.e.u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: self.trace.append(
            ["s", self.rd(uc.reg_read(UC_X86_REG_R9), "I")[0]]), begin=0x180d5c880, end=0x180d5c880)
        self.e.u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: self.trace.append(
            ["r", uc.reg_read(UC_X86_REG_RAX) & 0xff]), begin=0x180d6a23f, end=0x180d6a23f)
        # queue pushes 0x180d64df0(queue, &id)
        self.e.u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: self.trace.append(
            ["q", self.rd(uc.reg_read(UC_X86_REG_RDX), "I")[0]]), begin=0x180d64df0, end=0x180d64df0)

    def rd(self, p, fmt):
        return struct.unpack("<" + fmt, bytes(self.e.u.mem_read(p, struct.calcsize("<" + fmt))))

    def dump(self, M):
        out = {"hdr": list(self.rd(M, "26I")), "del": self.rd(M + 0x110, "q")[0]}
        for name, off, size, handles, words in MAPS:
            n, mem = self.rd(M + off, "i4xQ")
            tn, tmem = self.rd(M + off + 0x18, "i4xQ")
            head, tail = self.rd(M + off + 0x30, "II")
            els = []
            for i in range(n):
                b = mem + i * size
                els.append([self.rd(b + h, "I")[0] for h in handles] + [self.rd(b + w, "I")[0] for w in words])
            tab = [list(self.rd(tmem + 0x18 * i, "i4xI")) for i in range(tn)]
            out[name] = {"el": els, "tab": tab, "free": [head, tail]}
        return out

    def hook(self, uc, addr, size, data):
        self.stages.append([HOOKS[addr], self.dump(uc.reg_read(UC_X86_REG_RBP) - 0x10)])
        self.stages[-1][1]["trace"] = self.trace
        self.trace = []


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    res = []
    for c in cases:
        k = Core()
        out = k.remesh(c)
        res.append({"stages": k.stages, "out": out})
        print(len(res), len(k.stages), flush=True)
    json.dump(res, open(sys.argv[2], "w"))

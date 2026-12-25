"""scenesystem.dll 20261124 FUN_180154170 (the shadow atlas manager's allocate with LRU eviction, over the allocator
FUN_180083610 / FUN_180083c30 / FUN_180083d20 / FUN_180084df0 / FUN_180084320 / FUN_180085440 ...) in unicorn: the
expected outputs of web/src/lib/lights/shadow-atlas-cache.ts allocate (shadow-alloc.vectors.json).

A manager struct is zeroed, +8 = 6 attempts, the allocator at +0x118 built with FUN_180083610(6144, 6144, 32). A
seeded sequence of operations runs: "a" w h (allocate; a success becomes a cached entry +0x1c8 / +0x1d0 with last use
and creation = the frame), "f" (frame +0xd4 + 1), "t" i (entry i used this frame), "x" i (entry i freed: FUN_180085440,
removed by swapping the last in). After each "a": the result and the entries' keys in order.

python tools/re/lights/shadow_alloc_emu.py > web/src/lib/lights/shadow-alloc.vectors.json
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hammer_emu import HammerEmu  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX  # noqa: E402

ENTRY = 0x68
MAX_ENTRIES = 512


class SceneEmu(HammerEmu):
    def __init__(self):
        self.sizes = {}
        u_alloc = self._h_vec_alloc

        def calc(uc):
            n, want = uc.reg_read(UC_X86_REG_RCX) & 0xffffffff, uc.reg_read(UC_X86_REG_R8) & 0xffffffff
            uc.reg_write(UC_X86_REG_RAX, max(want, n * 2, 4))
            self._ret(uc)

        def nop(uc):
            self._ret(uc)

        def tid(uc):
            uc.reg_write(UC_X86_REG_RAX, 1)
            self._ret(uc)
        super().__init__("scenesystem_20261124.dll", "tier0_20261124.dll",
                         extra={b"UtlVectorMemory_Alloc": u_alloc, b"UtlVectorMemory_CalcNewAllocationCount": calc,
                                b"?Purge@CBufferString@@QEAAXH@Z": nop,
                                b"GetCurrentThreadId": tid, b"ThreadAtomicNotifyOne": nop})
        # g_pMemAlloc: the IAT slot points at a cell holding the IMemAlloc object; vf 1 Alloc, 2 Realloc, 3 Free
        obj = self.malloc(16)
        vt = self.malloc(8 * 64)
        cell = self.malloc(8)
        self.u.mem_write(cell, struct.pack("<Q", obj))
        self.u.mem_write(obj, struct.pack("<Q", vt))
        for k in range(64):
            fn = {1: self._h_alloc, 2: self._h_realloc, 3: nop}.get(k) or self._unhandled("IMemAlloc vf %d" % k)
            self.u.mem_write(vt + 8 * k, struct.pack("<Q", self._stub(fn)))
        self.pe.parse_data_directories()
        for e in self.pe.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                if i.name == b"g_pMemAlloc":
                    self.u.mem_write(i.address, struct.pack("<Q", cell))
        self.img = bytes(self.u.mem_read(self.base, len(self.img)))
        self.heap_keep = self.brk

    def _new(self, n, old=0, size=0):
        p = self.malloc(max(n, 16))
        self.u.mem_write(p, bytes(max(n, 16)))
        if old and size:
            self.u.mem_write(p, bytes(self.u.mem_read(old, min(size, n))))
        self.sizes[p] = n
        return p

    def _h_vec_alloc(self, uc):
        old, new, olds = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9)
        uc.reg_write(UC_X86_REG_RAX, self._new(new, old, olds))
        self._ret(uc)

    def _h_alloc(self, uc):
        uc.reg_write(UC_X86_REG_RAX, self._new(uc.reg_read(UC_X86_REG_RDX)))
        self._ret(uc)

    def _h_realloc(self, uc):
        old, n = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)
        uc.reg_write(UC_X86_REG_RAX, self._new(n, old, self.sizes.get(old, 0)))
        self._ret(uc)


def rd(emu, p, fmt):
    return struct.unpack(fmt, emu.read(p, struct.calcsize(fmt)))


def main():
    emu = SceneEmu()
    rnd = random.Random(20261124)
    sizes = [64, 128, 192, 256, 320, 384, 448, 512, 640, 768, 1024, 1280, 1536, 2048, 4096, 96, 33, 1000]
    runs = []
    for run in range(4):
        emu.fresh()
        mgr = emu.put(bytes(0x300))
        emu.u.mem_write(mgr + 8, struct.pack("<I", 6))
        emu.call(0x180083610, (mgr + 0x118, 6144, 6144, 32))
        ents = emu.put(bytes(ENTRY * MAX_ENTRIES))
        emu.u.mem_write(mgr + 0x1d0, struct.pack("<Q", ents))
        out = emu.put(bytes(16))
        frame, key, ops = 1, 0, []
        emu.u.mem_write(mgr + 0xd4, struct.pack("<i", frame))
        for step in range(260):
            n = rd(emu, mgr + 0x1c8, "<i")[0]
            r = rnd.random()
            if r < 0.12:
                frame += 1
                emu.u.mem_write(mgr + 0xd4, struct.pack("<i", frame))
                ops.append(["f"])
                continue
            if r < 0.2 and n:
                i = rnd.randrange(n)
                emu.u.mem_write(ents + ENTRY * i + 0x2c, struct.pack("<i", frame))
                ops.append(["t", i])
                continue
            if r < 0.27 and n:
                i = rnd.randrange(n)
                emu.call(0x180085440, (mgr + 0x118, ents + ENTRY * i + 0x20))
                if i != n - 1:
                    emu.u.mem_write(ents + ENTRY * i, emu.read(ents + ENTRY * (n - 1), ENTRY))
                emu.u.mem_write(mgr + 0x1c8, struct.pack("<i", n - 1))
                ops.append(["x", i])
                continue
            if run % 2 == 0:
                w = h = rnd.choice(sizes)
            else:
                w, h = rnd.choice(sizes), rnd.choice(sizes)
            emu.call(0x180154170, (mgr, out, w, h))
            handle, x, y, rw, rh = rd(emu, out, "<I4H")
            if handle:
                n = rd(emu, mgr + 0x1c8, "<i")[0]
                assert n < MAX_ENTRIES
                e = ents + ENTRY * n
                emu.u.mem_write(e, struct.pack("<Q", key))
                emu.u.mem_write(e + 0x20, struct.pack("<I4H", handle, x, y, rw, rh))
                emu.u.mem_write(e + 0x2c, struct.pack("<ii", frame, frame))
                emu.u.mem_write(mgr + 0x1c8, struct.pack("<i", n + 1))
                key += 1
            n = rd(emu, mgr + 0x1c8, "<i")[0]
            ents_now = [rd(emu, ents + ENTRY * i, "<Q")[0] for i in range(n)]
            ops.append(["a", w, h, [handle, x, y, rw, rh], ents_now])
        runs.append(ops)
    # FUN_1804a3690(desc, &w, &h, size, border): the inverse at desc +0x40
    sizes = []
    for k in range(400):
        emu.fresh()
        inv = [rnd.uniform(-300, 300) for _ in range(12)] + [rnd.uniform(-0.01, 0.01), rnd.uniform(-0.01, 0.01), rnd.uniform(-1, 1), rnd.uniform(0.5, 2)]
        if k % 5 == 0:
            inv[12:16] = [0, 0, 0, 1]
        inv = [struct.unpack("<f", struct.pack("<f", v))[0] for v in inv]
        desc = emu.put(bytes(0x40) + struct.pack("<16f", *inv) + bytes(0x40))
        wh = emu.put(bytes(8))
        size, border = rnd.choice([64, 128, 256, 512, 960, 1024, 37, 2000]), rnd.choice([0, 8, 32])
        ok = emu.call(0x1804a3690, (desc, wh, wh + 4, size), stack=(border,)) & 0xff
        sizes.append([inv, size, border, ok] + list(rd(emu, wh, "<ii")))
    print(json.dumps({"runs": runs, "sizes": sizes}, separators=(",", ":")))


if __name__ == "__main__":
    main()

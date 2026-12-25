"""hammer.dll 20261112's isotropic surface remesher 0x180d5f380 ("PerformIsotropicSurfaceRemeshing") in unicorn, called
as prop_deformable's nav input 0x180b32f40 calls it: (out, verts, nverts, indices, ntris, params) with params
{+0x00 100.0f, +0x04 5, +0x08 10 (8 bytes), +0x10 0 (8 bytes), +0x18 1.0f, +0x1c 0.9f, +0x20 40.0f, +0x28 0 (8 bytes),
+0x30 1 (the worker cap: one, so the serial loop), +0x38 0, +0x40 / +0x48 no feature edges}. The expected outputs of
web/src/lib/navgen/remesh/.

    python remesh_emu.py [remesh|stages] <cases.json> <out.json>
cases: [{"v": [x, y, z, …] floats, "t": [i, j, k, …], "params"?: {key: value} overrides}]
out:   [{"stats": [f, i, i, i], "t": [...], "v": [...], "e": [[a, b, c, d] …]}]

Uses weld_emu.py's emulator (hammer + relocated tier0, fake g_pMemAlloc). Plat_RelativeTicks returns 0 (timing only);
a TEB carries one TLS block (the remesher's walks keep a thread-local at +0x228); SRW locks are no-ops and
GetCurrentThreadId returns 1;
g_pThreadPool is a fake whose vf 0x38 (the worker count) returns 0, so even a larger cap takes the serial loop, and
whose vf 0x98 (tier0 20261112 CThreadPool 0x1800a6e80: a pool without threads, +0x130 == 0, runs the job on the
calling thread at 0x1800a7465 as job->vf 8(0)) does the same: FlipEdges 0x180d553f0 builds its first queue that way.
CUtlVector: count +0, memory +8, allocation count +0x10, flags +0x14.
"""
import json, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RAX, UC_X86_REG_GS_BASE, UC_X86_REG_XMM1  # noqa: E402,E501

REMESH = 0x180d5f380
NOOPS = {"AcquireSRWLockExclusive", "ReleaseSRWLockExclusive", "AcquireSRWLockShared", "ReleaseSRWLockShared",
         "WakeAllConditionVariable", "SleepConditionVariableSRW"}
PARAMS = [("f", 0x00, 100.0), ("i", 0x04, 5), ("q", 0x08, 10), ("q", 0x10, 0), ("f", 0x18, 1.0), ("f", 0x1c, 0.9),
          ("f", 0x20, 40.0), ("q", 0x28, 0), ("i", 0x30, 1), ("q", 0x38, 0), ("q", 0x40, 0), ("i", 0x48, 0)]
NAMES = ["target", "iterations", "p08", "p10", "p18", "p1c", "p20", "p28", "threads", "p38", "edges", "nedges"]


class Emu:
    def __init__(self):
        e = self.e = weld_emu.Emu()
        u = e.u
        ret0 = e.put(b"\x31\xc0\xc3")  # xor eax, eax; ret
        tid = e.put(b"\xb8\x01\x00\x00\x00\xc3")  # mov eax, 1; ret
        run_job = e.put(b"\x48\x89\xd1\x48\x8b\x01\x31\xd2\xff\x60\x08")  # mov rcx, rdx; mov rax, [rcx]; xor edx, edx; jmp [rax+8]
        slots = [ret0] * 64
        slots[0x98 // 8] = run_job
        vt = e.put(struct.pack("<64Q", *slots))
        pool = e.put(struct.pack("<Q", vt))
        u.mem_write(weld_emu.T0_EXPORTS["g_pThreadPool"], struct.pack("<Q", pool))
        # the half-edge walks read a thread-local (slot 0x228 of hammer's TLS block, _tls_index 0x186761e8c): a TEB
        # whose TLS array (gs:[0x58]) holds one block copied from the TLS template
        tls = weld_emu.hpe.DIRECTORY_ENTRY_TLS.struct
        block = e.put(bytes(u.mem_read(tls.StartAddressOfRawData, tls.EndAddressOfRawData - tls.StartAddressOfRawData)))
        arr = e.put(struct.pack("<Q", block))
        teb = e.put(bytes(0x100))
        u.mem_write(teb + 0x58, struct.pack("<Q", arr))
        u.mem_write(tls.AddressOfIndex, struct.pack("<I", 0))
        u.reg_write(UC_X86_REG_GS_BASE, teb)
        # one thread: kernel32's SRW locks and condition variable (the thread-safe static init guard) do nothing
        for d in weld_emu.hpe.DIRECTORY_ENTRY_IMPORT:
            for imp in d.imports:
                if imp.name and imp.name.decode() in NOOPS:
                    u.mem_write(imp.address, struct.pack("<Q", ret0))
                elif imp.name and imp.name.decode() == "GetCurrentThreadId":  # the one thread (FlipEdges' job mutex)
                    u.mem_write(imp.address, struct.pack("<Q", tid))
        t = weld_emu.T0_EXPORTS["Plat_RelativeTicks"]
        u.hook_add(UC_HOOK_CODE, self.ret0, begin=t, end=t)

    def ret0(self, uc, addr, size, data):
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RAX, 0)

    def arr(self, p, fmt, k=1, flat=False):
        """A CUtlVector at p (count +0, memory +8) of k-tuples (flattened with flat)."""
        n, _, mem = struct.unpack("<iiQ", bytes(self.e.u.mem_read(p, 16)))
        if n <= 0:
            return []
        vals = list(struct.unpack("<%d%s" % (n * k, fmt), bytes(self.e.u.mem_read(mem, n * k * 4))))
        return vals if k == 1 or flat else [vals[j:j + k] for j in range(0, len(vals), k)]

    def table(self, p):
        """A CUtlHashtable<int64> at p: (slot word, key lo, key hi) per slot; a free slot's stale key reads 0, 0."""
        _, _, mem, used, size = struct.unpack("<IIQii", bytes(self.e.u.mem_read(p, 0x18)))
        rows = [struct.unpack("<iiii", bytes(self.e.u.mem_read(mem + 16 * i, 16))) for i in range(size)] if size else []
        return [[r[0], r[2], r[3]] if r[0] >= 0 else [r[0], 0, 0] for r in rows]

    def setup(self, c):
        e = self.e
        v, t = c["v"], c["t"]
        V = e.put(struct.pack("<%df" % len(v), *v))
        T = e.put(struct.pack("<%di" % len(t), *t))
        prm = bytearray(0x50)
        over = c.get("params", {})
        for (k, off, dv), name in zip(PARAMS, NAMES):
            struct.pack_into("<" + k, prm, off, over.get(name, dv))
        if c.get("edges"):
            ed = [x for pr in c["edges"] for x in pr]
            struct.pack_into("<Qi", prm, 0x40, e.put(struct.pack("<%di" % len(ed), *ed)), len(c["edges"]))
        return V, len(v) // 3, T, len(t) // 3, e.put(bytes(prm))

    def mesh(self, M):
        return {"v": self.arr(M, "f", 3, True), "t": self.arr(M + 0x18, "i"), "f": self.table(M + 0x30),
                "ids": self.arr(M + 0x50, "i")}

    def stages(self, c):
        """The front stages one by one as 0x180d5f380 calls them, the mesh (0x68 bytes) after each; then the
        components of 0x180d4dbf0 (0x60 bytes each: verts, indices, triangle ids, edge pairs)."""
        e = self.e
        V, nv, T, nt, P = self.setup(c)
        src = e.put(struct.pack("<QiiQi", V, nv, 0, T, nt))
        M = e.put(bytes(0x68))
        e.u.mem_write(M + 0x48, struct.pack("<i", 32))
        out = {}
        e.call(0x180d62e80, M, src, P)
        out["build"] = self.mesh(M)
        e.call(0x180d63620, M, 0, 0, xmm={UC_X86_REG_XMM1: 0.001})
        out["weld"] = self.mesh(M)
        for name, fn in (("degenerate", 0x180d630b0), ("nonmanifold", 0x180d5fd90), ("orient", 0x180d616d0)):
            e.call(fn, M)
            out[name] = self.mesh(M)
        C = e.put(bytes(0x18))
        e.call(0x180d4dbf0, M, C)
        n, _, mem = struct.unpack("<iiQ", bytes(e.u.mem_read(C, 16)))
        out["components"] = [{"v": self.arr(mem + 0x60 * i, "f", 3, True), "t": self.arr(mem + 0x60 * i + 0x18, "i"),
                              "ids": self.arr(mem + 0x60 * i + 0x30, "i"),
                              "e": self.arr(mem + 0x60 * i + 0x48, "i", 2)} for i in range(n)]
        return out

    def remesh(self, c):
        e = self.e
        V, nv, T, nt, P = self.setup(c)
        out = e.put(bytes(0x60))
        e.call(REMESH, out, V, nv, T, stack=(nt, P))
        stats = list(struct.unpack("<fiii", bytes(e.u.mem_read(out, 16))))
        return {"stats": stats, "t": self.arr(out + 0x10, "i"), "v": self.arr(out + 0x28, "f", 3, True),
                "e": self.arr(out + 0x40, "i", 4)}


if __name__ == "__main__":
    mode = sys.argv[1] if sys.argv[1] in ("stages", "remesh") else "remesh"
    args = sys.argv[2:] if mode == sys.argv[1] else sys.argv[1:]
    cases = json.load(open(args[0]))
    res = []
    for c in cases:
        res.append(getattr(Emu(), mode)(c))
        print(len(res), flush=True)
    json.dump(res, open(args[1], "w"))

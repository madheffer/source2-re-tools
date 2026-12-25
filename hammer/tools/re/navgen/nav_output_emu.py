"""The nav generation output builder: hammer.dll 20261112's CNavMesh vf19 0x181232d80 run in unicorn on a CNavMesh from
the output factory's ctor 0x1812310e0, the expected outputs of web/src/lib/navgen/output-mesh.ts.

    python nav_output_emu.py <out.json> [count] [seed]

vf19(mesh, vd, polys, movables, ladder entries, input): vd and polys in navsystem's layout (nav_emu.py packers: 0x88
polys with their +0x80 connection lists), no movables, no ladders (output-ladders has its own vectors), input +0x90
markup volumes and +0x130 params with "custom settings" (+0x00 = 0) and no preset, so 0x18122d340 only copies them.
Outside the call tree's own work:
  - g_pMemAlloc is weld_emu.py's fake allocator plus AllocAligned (+0x20) / ReallocAligned (+0x28) / FreeAligned;
  - tier0 Msg / Warning / DevMsg / ConMsg answer at once, recording the format string;
  - g_pResourceSystem answers null to every call: the ctor's scripts/nav_hulls.vdata load (0x181233630) finds no
    resource and leaves +0x420 (CNavHullVDataFileManager) 0, which nothing of vf19 reads;
  - the ctor's place-name load 0x181242ba0 (scripts/population.txt through the filesystem, else navplace.db) returns
    at once: no function of vf19 reads the place names.
Out: per area {polygon, center, normal, min, max, attributes, stateFlags, hull, inGrid, flatFlags, id, index,
geometryVersion, lists: 8 x [[area index, edge]]}, the poly table (+0x198), the grid extents, msgs.
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
from nav_emu import pack_markup, pack_poly_conn, pack_positions, pack_records, unpack_poly_conn  # noqa: E402
from stageb_emu import StageEmu, setup  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX  # noqa

f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
CTOR, VF19, PLACES, RESOURCE_SYSTEM, CHKSTK = 0x1812310e0, 0x181232d80, 0x181242ba0, 0x182737c50, 0x181593210


class Emu(weld_emu.Emu):
    def __init__(self):
        super().__init__()
        self.msgs = []
        for name in ("Msg", "Warning", "DevMsg", "ConMsg", "DevWarning"):
            for k, a in weld_emu.T0_EXPORTS.items():
                if k == name:
                    self.u.hook_add(UC_HOOK_CODE, self.log, user_data=name, begin=a, end=a)
        self.u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: self.ret(uc, 0), begin=PLACES, end=PLACES)
        self.u.hook_add(UC_HOOK_CODE, self.chkstk, begin=CHKSTK, end=CHKSTK)
        # g_pResourceSystem (0x182737c50): every vf answers null, so the ctor's scripts/nav_hulls.vdata load
        # (0x181233630, vf 0x140 "CNavHullVData") finds no resource and leaves +0x420 = 0
        null = self.put(b"\x31\xc0\xc3")
        rvt = self.put(struct.pack("<Q", null) * 0x60)
        self.u.mem_write(RESOURCE_SYSTEM, struct.pack("<Q", self.put(struct.pack("<Q", rvt))))
        if os.environ.get("NAV_OUT_DEBUG"):
            from unicorn import UC_HOOK_MEM_READ_UNMAPPED, UC_HOOK_MEM_WRITE_UNMAPPED
            from unicorn.x86_const import UC_X86_REG_RIP
            self.trail = []

            def tr(uc, a, sz, d):
                if 0x180000000 <= a < 0x190000000 and (not self.trail or a - self.trail[-1] > 0x20 or a < self.trail[-1]):
                    self.trail = (self.trail + [a])[-12:]
            self.u.hook_add(UC_HOOK_CODE, tr)
            self.u.hook_add(UC_HOOK_MEM_READ_UNMAPPED | UC_HOOK_MEM_WRITE_UNMAPPED, lambda uc, acc, a, sz, v, d: print(
                "unmapped", hex(a), "rip", hex(uc.reg_read(UC_X86_REG_RIP)), [hex(x) for x in self.trail]) and False)

    def chkstk(self, uc, addr, size, data):
        """__chkstk probes the pages below rsp through the TEB (gs): the emulated stack is mapped, so it returns with
        rax kept (the caller subtracts it)."""
        from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RIP
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", bytes(uc.mem_read(sp, 8)))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)

    def log(self, uc, addr, size, name):
        fmt = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RCX), 200)).split(b"\0")[0].decode("latin1")
        self.msgs.append([name, fmt])
        self.ret(uc, 0)

    def stub(self, uc, addr, size, data):
        slot = (addr - weld_emu.STUB) // 16
        rdx, r8 = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)
        if slot == 4:  # AllocAligned(size, align)
            uc.reg_write(UC_X86_REG_RAX, self.aligned(rdx, r8))
        elif slot == 5:  # ReallocAligned(ptr, size, align)
            p = self.aligned(r8, uc.reg_read(UC_X86_REG_R9))
            if rdx:
                uc.mem_write(p, bytes(uc.mem_read(rdx, min(self.sizes.get(rdx, 0), r8))))
            uc.reg_write(UC_X86_REG_RAX, p)
        elif slot == 6:  # FreeAligned
            uc.reg_write(UC_X86_REG_RAX, 0)
        else:
            super().stub(uc, addr, size, data)

    def aligned(self, n, align):
        align = max(align, 16)
        self.brk = (self.brk + align - 1) & ~(align - 1)
        return self.malloc(n)

    def utlvec(self, elems):
        mem = self.put(b"".join(elems)) if elems else 0
        return self.put(struct.pack("<iiQii", len(elems), 0, mem, len(elems), 0) + b"\0" * 8)

    def q(self, a):
        return struct.unpack("<Q", bytes(self.u.mem_read(a, 8)))[0]

    def i(self, a):
        return struct.unpack("<i", bytes(self.u.mem_read(a, 4)))[0]

    def fl(self, a, n):
        return list(struct.unpack("<%df" % n, bytes(self.u.mem_read(a, 4 * n))))


def connect(case):
    """navsystem's GenerateConnections 0x18006ea50 on the scene (as addjumps_emu.py): the polys vf19 gets."""
    e = StageEmu()
    proc, vd, polys = setup(e, case)
    e.call(0x18006ea50, proc, polys, 0, ("d", 1.0), ("d", 1.5), ("d", 0.5), ("d", 0.75), 1, ("d", 0.5), 1)
    return [unpack_poly_conn(e, b) for b in e.read_utlvec(polys, 0x88)]


def run(case):
    e = Emu()
    mesh = e.put(b"\0" * 0x428)
    e.call(CTOR, mesh)
    vd = e.put(b"\0" * 0x30)
    for off, elems in ((0, pack_positions(case["pos"])), (0x18, pack_records(case["recs"]))):
        mem = e.put(b"".join(elems)) if elems else 0
        e.u.mem_write(vd + off, struct.pack("<iiQii", len(elems), 0, mem, len(elems), 0))
    polys = e.utlvec([pack_poly_conn(e, p) for p in case["polys"]])
    movables, ladders = e.utlvec([]), e.utlvec([])
    inp = e.put(b"\0" * 0x200)
    mk = [pack_markup(m) for m in case["markups"]]
    e.u.mem_write(inp + 0x90, struct.pack("<iiQ", len(mk), len(mk), e.put(b"".join(mk)) if mk else 0))
    e.call(VF19, mesh, vd, polys, movables, stack=(ladders, inp))
    areas = []
    n, arr = e.i(mesh + 8), e.q(mesh + 0x10)
    ptrs = [e.q(arr + 8 * k) for k in range(n)]
    index = {p: k for k, p in enumerate(ptrs)}
    for a in ptrs:
        lists = []
        for d in range(8):
            lp = e.q(a + 0x70 + 8 * d)
            cnt = e.i(lp) if lp else 0
            lists.append([[index.get(e.q(lp + 8 + 16 * j), -2), bytes(e.u.mem_read(lp + 16 + 16 * j, 1))[0]]
                          for j in range(cnt)])
        areas.append({
            "polygon": e.i(a + 8), "center": e.fl(a + 0xc, 3), "normal": e.fl(a + 0x18, 3), "min": e.fl(a + 0x24, 3),
            "max": e.fl(a + 0x30, 3), "attributes": e.q(a + 0x40), "stateFlags": e.i(a + 0x48),
            "hull": bytes(e.u.mem_read(a + 0x58, 1))[0], "inGrid": bytes(e.u.mem_read(a + 0x59, 1))[0],
            "flatFlags": bytes(e.u.mem_read(a + 0x5a, 1))[0], "id": e.i(a + 0x60), "index": e.i(a + 0x64),
            "geometryVersion": e.i(a + 0x68), "lists": lists})
    t = mesh + 0x198

    def vec(off, esize):
        cnt, mem = e.i(t + off), e.q(t + off + 8)
        return [bytes(e.u.mem_read(mem + esize * k, esize)) for k in range(cnt)]
    table = {
        "flags": e.i(t), "extras": [list(struct.unpack("<3f", b[:12])) + [b[12]] for b in vec(0x08, 16)],
        "verts": [x for b in vec(0x20, 12) for x in struct.unpack("<3f", b)],
        "refCounts": [struct.unpack("<i", b)[0] for b in vec(0x38, 4)],
        "polys": [list(struct.unpack("<4i", b[:16])) + [struct.unpack("<b", b[16:17])[0]] for b in vec(0x68, 0x14)],
    }
    grid = {"cell": e.fl(mesh + 0xc8, 1)[0], "nx": e.i(mesh + 0xcc), "ny": e.i(mesh + 0xd0),
            "minX": e.fl(mesh + 0xd4, 1)[0], "minY": e.fl(mesh + 0xd8, 1)[0]}
    hrec = [bytes(e.u.mem_read(e.q(mesh + 0x128) + 0x50 * k, 0x50)).hex() for k in range(e.i(mesh + 0x120))]
    return {"areas": areas, "table": table, "grid": grid, "hullRecords": hrec, "msgs": e.msgs}


def quad(pos, polys, x0, y0, x1, y1, z, rng):
    base = len(pos) // 3
    zs = [z, z, z, z] if rng.random() < 0.7 else [z, z + rng.uniform(0, 8), z + rng.uniform(0, 8), z]
    pos.extend([x0, y0, zs[0], x1, y0, zs[1], x1, y1, zs[2], x0, y1, zs[3]])
    cnt = 4 if rng.random() < 0.8 else 3
    polys.append({"count": cnt, "verts": [base, base + 1, base + 2, base + 3][:cnt], "normal": [0.0, 0.0, 1.0],
                  "b40": rng.choice([0, 0, 1, 2]), "i44": rng.choice([0, 0, 8, 0x10, 0x18]), "b62": rng.choice([0, 1]),
                  "i04": rng.choice([-1, -1, 7, 3])})


def scene(rng):
    pos, polys = [], []
    size = rng.choice([32.0, 48.0, 100.0])
    for i in range(rng.randint(1, 4)):
        for j in range(rng.randint(1, 3)):
            if rng.random() < 0.1 and polys:
                continue
            quad(pos, polys, i * size, j * size, (i + 1) * size, (j + 1) * size, rng.choice([0.0, 0.0, 16.0]), rng)
    recs = []
    if rng.random() < 0.4:
        recs = [{"dir": [0.0, 0.0, -1.0], "isDefault": True} for _ in range(len(pos) // 3)]
        if rng.random() < 0.5:
            k = rng.randrange(len(recs))
            recs[k] = {"dir": [f32(0.1), 0.0, f32(-0.99)], "isDefault": False}
    markups = []
    for _ in range(rng.randint(0, 2)):
        markups.append({"localMin": [-8.0, -8.0, -8.0], "localMax": [8.0, 8.0, 8.0],
                        "xform": [1.0, 0, 0, f32(rng.uniform(0, 100)), 0, 1.0, 0, 0.0, 0, 0, 1.0, 0.0],
                        "attribute": rng.choice([0, 1, 0x12345]), "flag": rng.choice([0, 0, 1])})
    return {"pos": pos, "recs": recs, "polys": polys, "markups": markups}


if __name__ == "__main__":
    out_path = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 19)
    cases = []
    for k in range(count):
        c = scene(rng)
        c["polys"] = connect(c)
        c["result"] = run(c)
        print(k, len(c["polys"]), "polys ->", len(c["result"]["areas"]), "areas", c["result"]["grid"], flush=True)
        cases.append(c)
    json.dump(cases, open(out_path, "w"))

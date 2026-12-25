"""Run hammer.dll 20261112's subdivided-face pieces of 0x180cc46f0 (docs/re/NAV_TOOL.md §8 WP2 round 9,
web/src/features/nav-tool/gather/gravity-subdiv.ts) in unicorn:
  - 0x180cfe0f0(poly, h, n, n, p, q, out, 0x600): the patch's triangle records (a, b, t);
  - 0x180d03d80(poly, h, 0, 0, out, 0, 0, 0x121): the corner's displaced grid (0x180cf8690, 0x180cf9470,
    0x180cf6d50 run as they are).

    python gravity_subdiv_emu.py <out.json>

The polymesh is one face of k corners: half-edge i has head vertex i and next (i + 1) % k, corner index i, the face's
first half-edge is 0. The topology reads are hooked (0x180cc4210 first half-edge, 0x180cc73e0 next, 0x180ccae80 head,
0x180cc2900 face, 0x180cc1130 corner, 0x180cc11b0 vertex index, 0x180ca3af0 corner count); the handle table
(+0x68 / +0x70 / +0x58), the level bytes (+0x1b38), the position stream (+0x688 / +0x8cc / +0x8d8) and the
displacement stream (+0x1b18 / +0x1d40 / +0x1d58) are laid out in emulated memory. __chkstk returns at once.
Uses weld_emu.py's emulator (hammer + relocated tier0, fake g_pMemAlloc).
"""
import json, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import *  # noqa: E402,F403

F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]


def emu(k, levels, verts, disp):
    e = weld_emu.Emu()
    u = e.u
    poly = e.put(b"\0" * 0x2000)
    table = e.put(b"\0" * (0x18 * k))
    for i in range(k):  # entry i: +0 record index 0, +8 the handle (index i, generation 0)
        u.mem_write(table + i * 0x18, struct.pack("<i", 0))
        u.mem_write(table + i * 0x18 + 8, struct.pack("<I", i))
    recs = e.put(b"\0" * 0x50)
    u.mem_write(poly + 0x58, struct.pack("<Q", recs))
    u.mem_write(poly + 0x68, struct.pack("<I", k))
    u.mem_write(poly + 0x70, struct.pack("<Q", table))
    lv = e.put(bytes(levels))
    u.mem_write(poly + 0x1b38, struct.pack("<Q", lv))
    pos = e.put(struct.pack("<%df" % (3 * k), *[x for v in verts for x in v]))
    u.mem_write(poly + 0x688, struct.pack("<H", 0x0002))  # type 2, stream 0
    u.mem_write(poly + 0x8cc, b"\x01")
    u.mem_write(poly + 0x8d8 + 8, struct.pack("<Q", pos))
    if disp is not None:
        ptrs = [e.put(struct.pack("<%df" % (3 * len(d)), *[x for v in d for x in v])) if d else 0 for d in disp]
        arr = e.put(struct.pack("<%dQ" % k, *ptrs))
        u.mem_write(poly + 0x1b18, struct.pack("<H", 0x0000))  # displacement stream 0 (high byte)
        u.mem_write(poly + 0x1d40, b"\x01")
        u.mem_write(poly + 0x1d58, struct.pack("<Q", arr))
    else:
        u.mem_write(poly + 0x1b18, struct.pack("<H", 0xff00))

    rdh = lambda uc, reg: struct.unpack("<I", uc.mem_read(uc.reg_read(reg), 4))[0] & 0x3fffff

    def out_handle(uc, v):
        o = uc.reg_read(UC_X86_REG_RDX)
        uc.mem_write(o, struct.pack("<IIII", v, 0, 0, 0))
        e.ret(uc, o)
    hooks = {
        0x180cc4210: lambda uc: out_handle(uc, 0),
        0x180cc73e0: lambda uc: out_handle(uc, (rdh(uc, UC_X86_REG_R8) + 1) % k),
        0x180ccae80: lambda uc: out_handle(uc, rdh(uc, UC_X86_REG_R8)),
        0x180cc2900: lambda uc: out_handle(uc, 0),
        0x180cc1130: lambda uc: e.ret(uc, rdh(uc, UC_X86_REG_RDX)),
        0x180cc11b0: lambda uc: e.ret(uc, rdh(uc, UC_X86_REG_RDX)),
        0x180ca3af0: lambda uc: e.ret(uc, k),
    }
    for a, fn in hooks.items():
        u.hook_add(UC_HOOK_CODE, (lambda fn: lambda uc, addr, s, d: fn(uc))(fn), begin=a, end=a)

    def chkstk(uc, a, s, d):
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
    u.hook_add(UC_HOOK_CODE, chkstk, begin=0x181593210, end=0x181593210)
    return e, poly


def records(level, p, q):
    e, poly = emu(1, [level], [[0, 0, 0]], None)
    h = e.put(struct.pack("<IIII", 0, 0, 0, 0))
    out = e.put(b"\0" * (0x600 * 12))
    n = 1 << ((level - 1) & 31) if level else 1
    e.call(0x180cfe0f0, poly, h, n, n, stack=(p, q, out, 0x600))
    c = e.u.reg_read(UC_X86_REG_RAX) & 0xffffffff
    raw = bytes(e.u.mem_read(out, 12 * c))
    return [list(struct.unpack("<iiI", raw[12 * i:12 * i + 12])) for i in range(c)]


def grid(levels, verts, disp, corner):
    e, poly = emu(len(verts), levels, verts, disp)
    h = e.put(struct.pack("<IIII", corner, 0, 0, 0))
    out = e.put(b"\0" * (0x121 * 12))
    e.call(0x180d03d80, poly, h, 0, 0, stack=(out, 0, 0, 0x121))
    c = e.u.reg_read(UC_X86_REG_RAX) & 0xffffffff
    return list(struct.unpack("<%dI" % (3 * c), e.u.mem_read(out, 12 * c))) if c else []


if __name__ == "__main__":
    rnd = random.Random(7)
    recs = []
    for level in (0, 1, 2, 3, 4, 5):
        for p, q in ((1, 1), (2, 1), (1, 4), (2, 2), (4, 8), (3, 5)):
            recs.append({"level": level, "p": p, "q": q, "r": records(level, p, q)})
    grids = []
    for k, level, dsp in ((4, 1, False), (4, 2, False), (4, 3, True), (3, 2, True), (5, 4, True), (6, 5, False), (4, 5, True)):
        verts = [[F(rnd.uniform(-300, 300)) for _ in range(3)] for _ in range(k)]
        levels = [level] * k
        n = 1 << (level - 1)
        disp = [[[F(rnd.uniform(-20, 20)) for _ in range(3)] for _ in range((n + 1) ** 2)] if dsp and c % 2 == 0 else None for c in range(k)] if dsp else None
        for corner in range(k):
            grids.append({"verts": verts, "level": level, "corner": corner, "disp": disp[corner] if disp else None,
                          "g": grid(levels, verts, disp, corner)})
    json.dump({"records": recs, "grids": grids}, open(sys.argv[1], "w"), separators=(",", ":"))
    print(len(recs), "record cases,", len(grids), "grids")

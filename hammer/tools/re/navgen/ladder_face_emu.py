"""Run hammer.dll 20261112's ladder face record FUN_180b318f0 (docs/re/NAV_TOOL.md §8 WP2, gather/gather-ladders.ts
ladderOfFace) in unicorn, on corner lists instead of a polymesh.

    python ladder_face_emu.py <cases.json> <out.json>
cases: [{"p": [[x,y,z], ...] (local corners in 0x180cc3780 order), "m": [12 floats, a 3x4 matrix by rows]}]
out:   [{"top": [3], "bottom": [3], "normal": [3], "width": f}]
The polymesh reads are replaced, everything else runs as is: FUN_180ca3af0 (the face's corner count) returns len(p);
FUN_180cc3290 (corners through the matrix) writes the corners each run through the dll's own 0x180bfde00 beforehand;
FUN_180ca2550 (the face normal) writes 0x180bfb320's normal of the local corners, also computed by the dll;
__chkstk returns at once.
Uses weld_emu.py's emulator (hammer + relocated tier0, fake g_pMemAlloc).
"""
import json, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import *  # noqa: E402,F403


def xf(e, reg):
    return struct.unpack("<f", struct.pack("<I", e.u.reg_read(reg) & 0xffffffff))[0]


def run(case):
    e = weld_emu.Emu()
    u = e.u
    P, M = case["p"], case["m"]
    mp = e.put(struct.pack("<12f", *M))
    world = []
    for p in P:  # 0x180bfde00(matrix, x, y, z) -> xmm0..2
        e.call(0x180bfde00, mp, xmm={UC_X86_REG_XMM0: p[0], UC_X86_REG_XMM1: p[1], UC_X86_REG_XMM2: p[2]})
        world.append([xf(e, UC_X86_REG_XMM0), xf(e, UC_X86_REG_XMM1), xf(e, UC_X86_REG_XMM2)])
    pp = e.put(struct.pack("<%df" % (3 * len(P)), *[x for p in P for x in p]))
    nn, dd = e.put(b"\0" * 16), e.put(b"\0" * 16)
    e.call(0x180bfb320, pp, len(P), nn, dd)
    normal = bytes(u.mem_read(nn, 12))

    def count(uc, a, s, d): e.ret(uc, len(P))
    def corners(uc, a, s, d):
        uc.mem_write(uc.reg_read(UC_X86_REG_R9), struct.pack("<%df" % (3 * len(world)), *[x for w in world for x in w]))
        e.ret(uc, 1)
    def facenormal(uc, a, s, d):
        uc.mem_write(uc.reg_read(UC_X86_REG_R8), normal)
        e.ret(uc, 0)
    def chkstk(uc, a, s, d):  # __chkstk 0x181593210 reads the TEB's stack limit (gs:[0x10]); the stack is mapped
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
    u.hook_add(UC_HOOK_CODE, chkstk, begin=0x181593210, end=0x181593210)
    u.hook_add(UC_HOOK_CODE, count, begin=0x180ca3af0, end=0x180ca3af0)
    u.hook_add(UC_HOOK_CODE, corners, begin=0x180cc3290, end=0x180cc3290)
    u.hook_add(UC_HOOK_CODE, facenormal, begin=0x180ca2550, end=0x180ca2550)
    face = e.put(b"\0" * 16)
    top, bot, wd, nm = e.put(b"\0" * 16), e.put(b"\0" * 16), e.put(b"\0" * 16), e.put(b"\0" * 16)
    e.call(0x180b318f0, 0, face, mp, top, stack=(bot, wd, nm))
    rd = lambda a, n: list(struct.unpack("<%df" % n, u.mem_read(a, 4 * n)))
    return {"top": rd(top, 3), "bottom": rd(bot, 3), "normal": rd(nm, 3), "width": rd(wd, 1)[0]}


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    res = [run(c) for c in cases]
    json.dump(res, open(sys.argv[2], "w"))
    for r in res:
        print(r)

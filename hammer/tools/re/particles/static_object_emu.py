"""What a scene object that is not animated answers a control point, run in unicorn on random objects: the box of its bones
(particles_20261124.dll 0x18004e6c0 with the cast to an animated object 0x18042b4a8 answering none) and its bounds in the world
(scenesystem_20261124.dll 0x18004dc80, then the whole units of 0x1800d5410). Writes the inputs and the result bits for
static-object.test.ts.

    python static_object_emu.py <out.json> [cases] [seed]   (HAMMER_BINARIES = the folder holding the 20261124 dlls)
"""
import json, struct, sys
import attr_emu as A
from attr_emu import *
import scene_model_emu as S

s, M = S.s, S.M
OBJ, LIST, OUT = HEAP + 0xa0_0000, HEAP + 0xa1_0000, HEAP + 0xa3_0000
KEPT = []


def none(uc, a, size, data):
    sp = uc.reg_read(UC_X86_REG_RSP); uc.reg_write(UC_X86_REG_RAX, 0); uc.reg_write(UC_X86_REG_RSP, sp + 8); uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
u.hook_add(UC_HOOK_CODE, none, begin=0x18042b4a8, end=0x18042b4a8)
some_of = lambda p: R.random() < p


def quat(p=0.15):
    if some_of(p): return [0.0, 0.0, 0.0, 1.0]
    q = [R.gauss(0, 1) for _ in range(4)]; n = sum(x * x for x in q) ** 0.5
    return [F(x / n) for x in q]


scale = lambda: R.choice([1.0, 1.0, F(R.uniform(0.2, 4))])
def matrix(sc): return S.world([[-1, *r3(300), sc, *quat()]], [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0])
def box(): lo = r3(60); return [*lo, *(F(x + abs(y)) for x, y in zip(lo, r3(120)))]


def one():
    o = matrix(scale()); meshes = [dict(mask=R.choice([1, 2, 3, 4]), bind=matrix(1.0) if some_of(0.8) else None, pieces=[box() for _ in range(R.choice([1, 1, 2]))]) for _ in range(R.randint(1, 3))]
    mask = R.choice([1, 2, 3, 7, 8]); view = [0.0] * 6 if some_of(0.4) else box(); hull = box()
    # the bones: the object, its list of pieces, their model and its meshes
    u.mem_write(OBJ, bytes(0x200)); u.mem_write(LIST, bytes(0x1_0000)); u.mem_write(OUT, bytes(0x200))
    put(OBJ + 0x30, o); u64(OBJ + 0x78, 6); u64(OBJ + 0x10, LIST); u64(LIST + 8, LIST + 0x100); u64(LIST + 0x100, LIST + 0x200)
    model = LIST + 0x200; i32(model + 0x70, len(meshes)); u64(model + 0x78, LIST + 0x800)
    for i, m in enumerate(meshes):
        p, b = LIST + 0x1000 + 0x400 * i, LIST + 0x8000 + 0x100 * i; u64(LIST + 0x800 + 8 * i, p)
        if m["bind"]: i32(p + 0xe0, 1); u64(p + 0xe8, b); put(b + 0x10, m["bind"])
    u64(OUT + 0x28, OUT + 0x80)
    call(0x18004e6c0, 0, OUT, 0, 0, (OBJ,))
    bones = get(OUT + 0x80, 6) + get(OUT + 0x80 + 0x20, 8); count = struct.unpack("<h", u.mem_read(OUT + 0x1c, 2))[0]
    # the bounds
    e = M + 0x1000; s.mem_write(M, bytes(0x8000)); S.put(e + 0x30, o); S.q64(e + 0x78, 6); s.mem_write(e + 0x97, bytes([mask]))
    d = M + 0x5000; S.q64(d, d + 0x40); mvt = d + 0x40; S.q64(mvt + 0x50, M + 0x6f00); s.mem_write(M + 0x6f00, b"\x48\xb8" + struct.pack("<Q", M + 0x6000) + b"\xc3")
    S.put(M + 0x6018, hull); S.put(M + 0x6030, view)
    all_ = [(m["mask"], b) for m in meshes for b in m["pieces"]]
    for i, (k, b) in enumerate(all_):
        z, t = M + 0x2000 + 0x100 * i, M + 0x3000 + 0x40 * i
        S.q64(z, d + 0x40); S.q64(z + 0x18, t); S.q64(z + 0x38, k); S.q64(z + 0x58, z + 0x100 if i + 1 < len(all_) else 0); S.put(t, b)
    S.q64(e + 0x10, M + 0x2000); S.q64(e + 0xb8, 1); S.q64(e + 0x20, M + 0x400)
    sysm = M + 0x7000; S.q64(0x180897be0, sysm); S.q64(sysm, sysm + 0x10); S.q64(sysm + 0x10 + 0xe0, 0x1800d5410)
    S._call(0x18004dc80, 0x1800d552a, (e,))
    lo = S.get(M + 0x400, 3); hi = struct.unpack("<4f", s.reg_read(UC_X86_REG_XMM6).to_bytes(16, "little"))[:3]
    return dict(object=o, meshes=meshes, mask=mask, view=view, hull=hull, count=count, bones=bones, bounds=[U32(x) for x in [*lo, *hi]])


if __name__ == "__main__":
    a = sys.argv; A.H.R.seed(int(a[3]) if len(a) > 3 else 20261225)
    out = [one() for _ in range(int(a[2]) if len(a) > 2 else 60)]
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases")

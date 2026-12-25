"""plane_emu.py -- the material thumbnail's plane and camera of assetpreview.dll 20261124 under unicorn, for the vectors
of web/src/features/assets/material-plane.test.ts (docs/re/ASSETBROWSER.md 4.1).

    python plane_emu.py <out.json>

- 0x1806d1590 (CreateTesselatedPlane) with the arguments 0x1806d32a7..0x1806d333c gives it: 20 segments, the offset
  (0, 0, 1), the plane's mins and size, the UV corners, no blend weights of its own ("layers": with them), the identity rotation. The render
  device, its context and the buffers are one stub object whose locks hand out plain memory; the vertices (0x60 bytes)
  and 16-bit indices are read back from it.
- 0x1806da5a0 (the framing) for the plane's box in modes 2 and 3, FOV 30, square and other pictures.
tier0's V_tanf / V_atanf are the C runtime's (tier0 forwards them); every other import is refused.
"""
import ctypes
import json
import struct
import sys

import pefile
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX,
                               UC_X86_REG_RIP, UC_X86_REG_XMM0, UC_X86_REG_XMM3)

DLL = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries/assetpreview_20261124.dll"
STACK, HEAP, STUB, IMPORTS, DONE = 0x7000_0000, 0x1_0000_0000, 0x7ffd_0000, 0x7ffe_0000, 0x7fff_0000
crt = ctypes.CDLL("ucrtbase")
for n in ("tanf", "atanf", "sinf", "cosf"):
    getattr(crt, n).restype, getattr(crt, n).argtypes = ctypes.c_float, [ctypes.c_float]

pe = pefile.PE(DLL)
base = pe.OPTIONAL_HEADER.ImageBase
img = bytes(pe.get_memory_mapped_image())
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(base, (len(img) + 0xffff) & ~0xffff, UC_PROT_ALL)
u.mem_write(base, img)
u.mem_map(STACK, 0x10_0000)
u.mem_map(HEAP, 0x40_0000)
u.mem_map(STUB, 0x3_0000, UC_PROT_ALL)
u.mem_write(STUB, b"\xc3" * 0x3_0000)
names = {}
for d in pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports:
        at = IMPORTS + 16 * len(names)
        names[at] = (i.name or b"").decode()
        u.mem_write(i.address, struct.pack("<Q", at))

OBJ, VTABLE, VERTS, INDICES, ARGS = HEAP, HEAP + 0x1000, HEAP + 0x1_0000, HEAP + 0x8_0000, HEAP + 0x10_0000
u.mem_write(OBJ, struct.pack("<Q", VTABLE))
u.mem_write(VTABLE, b"".join(struct.pack("<Q", STUB + 16 * i) for i in range(0x100)))
RENDER_DEVICE = 0x182f9a290
CONTEXT = 0x18039d990  # makes the render context: {context, its owner} at rcx
F = lambda *v: struct.pack("<%df" % len(v), *v)


def low(reg):
    return struct.unpack("<f", (u.reg_read(reg) & 0xffffffff).to_bytes(4, "little"))[0]


def ret(v):
    sp = u.reg_read(UC_X86_REG_RSP)
    u.reg_write(UC_X86_REG_RAX, v)
    u.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", u.mem_read(sp, 8))[0])
    u.reg_write(UC_X86_REG_RSP, sp + 8)


def hook(uc, at, size, _):
    if at == CONTEXT:
        u.mem_write(u.reg_read(UC_X86_REG_RCX), struct.pack("<QQ", OBJ, OBJ))
        ret(0)
    elif STUB <= at < STUB + 0x1000:
        vf = (at - STUB) // 16 * 8
        if vf in (0x1f0, 0x1e0):  # lock the vertices / the indices
            u.mem_write(u.reg_read(UC_X86_REG_R9), struct.pack("<Q", VERTS if vf == 0x1f0 else INDICES))
        ret({0x110: 1, 0x128: 2, 0x3a0: OBJ, 0x1f0: 1, 0x1e0: 1}.get(vf, 0))
    elif at in names:
        f = {"V_tanf": crt.tanf, "V_atanf": crt.atanf, "V_sinf": crt.sinf, "V_cosf": crt.cosf}[names[at]]
        u.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", F(f(low(UC_X86_REG_XMM0))))[0])
        ret(0)


u.hook_add(UC_HOOK_CODE, hook, begin=STUB, end=STUB + 0x2_ffff)
u.hook_add(UC_HOOK_CODE, hook, begin=CONTEXT, end=CONTEXT)
u.mem_write(RENDER_DEVICE, struct.pack("<Q", OBJ))


def call(fn, regs, stack, xmm3=None):
    sp = STACK + 0x8_0008
    u.mem_write(sp, struct.pack("<Q", DONE) + b"\0" * 32 + b"".join(struct.pack("<Q", x) for x in stack))
    u.reg_write(UC_X86_REG_RSP, sp)
    for r, v in zip((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), regs):
        u.reg_write(r, v)
    if xmm3 is not None:
        u.reg_write(UC_X86_REG_XMM3, struct.unpack("<I", F(xmm3))[0])
    u.emu_start(fn, DONE)


pair = lambda x, y: struct.unpack("<Q", F(x, y))[0]


def plane(mins, maxs, uv, layer=None):
    a = lambda i: ARGS + 0x100 * i
    u.mem_write(a(0), F(0, 0, 1))
    u.mem_write(a(1), F(uv[0], uv[1], 0, uv[2], uv[3], 0))
    u.mem_write(a(6), F(*(layer or (0, 0, 0, 0))))
    u.mem_write(a(7), F(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0))
    size = [struct.unpack("<f", F(maxs[k] - mins[k]))[0] for k in (0, 1)]
    call(0x1806d1590, (20, a(0), pair(*mins), pair(*size)), (a(1), a(2), a(3), a(4), a(5), int(layer is not None), a(6), a(7)))
    nv, ni = (struct.unpack("<I", u.mem_read(a(k), 4))[0] for k in (4, 5))
    v = [struct.unpack("<13fI10f", u.mem_read(VERTS + 0x60 * i, 0x60)) for i in range(nv)]
    return {"mins": mins, "maxs": maxs, "uv": uv, "verts": v, "indices": list(struct.unpack("<%dH" % ni, u.mem_read(INDICES, 2 * ni)))}


def frame(mins, maxs, mode, size=(256, 256)):
    a = lambda i: ARGS + 0x1000 + 0x100 * i
    u.mem_write(a(0), F(mins[0], mins[1], -1))
    u.mem_write(a(1), F(maxs[0], maxs[1], 1))
    w, h = struct.unpack("<2I", F(*size))
    for k in (2, 3, 4, 5):
        u.mem_write(a(k), F(5, 0, 0))
    call(0x1806da5a0, (a(0), a(1), mode, 0), (w, h, a(2), a(3), a(4), a(5)), 30.0)
    return {"mins": mins, "maxs": maxs, "mode": mode, "size": size, "pos": struct.unpack("<3f", u.mem_read(a(2), 12)),
            "angles": struct.unpack("<3f", u.mem_read(a(3), 12))}


if __name__ == "__main__":
    boxes = [((0, 0), (32, 32)), ((0, 0), (32, 16)), ((0, 0), (8, 32)), ((-50, -12.5), (50, 12.5))]
    # the picture of hammer 0x18028fac0 has the texture's own size
    wide = [((0, 0), (32, 16), (1024, 512)), ((0, 0), (8, 32), (256, 1024)), ((0, 0), (32, 32), (1440, 1440)), ((0, 0), (32, 24), (1023, 767)), ((-50, -12.5), (50, 12.5), (512, 512))]
    out = {"planes": [plane((0, 0), (32, 32), (0, 0, 1, 1)), plane((-50, -12.5), (50, 12.5), (0.25, 0.5, 2, 1.5))],
           "frames": [frame(lo, hi, m) for lo, hi in boxes for m in (2, 3)]
           + [frame(lo, hi, m, s) for lo, hi, s in wide for m in (2, 3)],
           "layers": [plane((0, 0), (32, 16), (0, 0, 1, 1), l) for l in ((1, 0, 0, 0), (0, 0, 1, 0))]}
    json.dump(out, open(sys.argv[1], "w"))
    print(out["planes"][0]["verts"][:2], out["planes"][0]["indices"][:12], *out["frames"], sep="\n")

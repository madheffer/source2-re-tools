"""What scenesystem_20261124.dll does with a particle's animated model, run in unicorn, for model_points_emu.py: the bones'
world matrices out of their local places (0x1804b4890), and an object's bounds in the world (0x18049bfb0, then the whole
units of the scene system's vf 0xe0, 0x1800d5410)."""
import os, struct
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, UC_HOOK_CODE
from unicorn.x86_const import *
from emu_base import BIN

_p = pefile.PE(os.path.join(BIN, "scenesystem_20261124.dll"), fast_load=True)
_b, _img = _p.OPTIONAL_HEADER.ImageBase, _p.get_memory_mapped_image()
STACK, DONE, M = 0x7000_0000, 0x7fff_0000, 0x5000_0000
s = Uc(UC_ARCH_X86, UC_MODE_64)
s.mem_map(_b, (len(_img) + 0xfff) & ~0xfff, UC_PROT_ALL); s.mem_write(_b, _img)
s.mem_map(STACK, 0x10_0000); s.mem_map(DONE, 0x1000); s.mem_write(DONE, b"\xf4"); s.mem_map(M, 0x10_0000)
PARENTS = []
put = lambda at, v: s.mem_write(at, struct.pack("<%df" % len(v), *v))
get = lambda at, n: list(struct.unpack("<%df" % n, s.mem_read(at, 4 * n)))
q64 = lambda at, *v: s.mem_write(at, struct.pack("<%dQ" % len(v), *v))


def _returns(at, value):
    def hook(uc, a, size, data):
        sp = uc.reg_read(UC_X86_REG_RSP); uc.reg_write(UC_X86_REG_RAX, value(uc) & 0xffffffff)
        uc.reg_write(UC_X86_REG_RSP, sp + 8); uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
    s.hook_add(UC_HOOK_CODE, hook, begin=at, end=at)


_returns(0x1804af420, lambda uc: 0)  # where the bones start in the pose
_returns(0x1804b0050, lambda uc: PARENTS[uc.reg_read(UC_X86_REG_RDX) & 0xffffffff])  # a bone's parent


def _call(fn, end, regs, stack=()):
    sp = STACK + 0xf_0000 - 8
    s.mem_write(sp, struct.pack("<Q", DONE)); q64(sp + 0x28, *stack) if stack else None
    s.reg_write(UC_X86_REG_RSP, sp)
    for r, v in zip((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), regs): s.reg_write(r, v)
    s.emu_start(fn, end)


def world(bones, root):
    """bones: [parent, x, y, z, scale, quaternion]; root: the object's three rows."""
    n = len(bones); PARENTS[:] = [b[0] for b in bones]
    pose, handle, out = M + 0x100, M + 0x40, M + 0x4_0000
    s.mem_write(M, bytes(0x200)); q64(pose, handle, M + 0x1000); s.mem_write(pose + 0x1c, struct.pack("<i", n)); q64(handle, M + 0x60); q64(M + 0x60, M + 0x80)
    for i, b in enumerate(bones): put(M + 0x1000 + 0x20 * i, b[1:])
    put(M + 0x200, root)
    s.mem_write(out, bytes(0x30 * n))
    _call(0x1804b4890, DONE, (pose, M + 0x200, n, out), (0,))  # the last: the bones wanted, none for all
    return get(out, 12 * n)


def bounds(m, b):
    put(M + 0x200, m); put(M + 0x240, b[:3]); put(M + 0x250, b[3:])
    _call(0x18049bfb0, DONE, (M + 0x200, M + 0x240, M + 0x250, M + 0x260), (M + 0x270,))
    o = M + 0x300; s.mem_write(o, bytes(0x100)); q64(o + 0xb8, 1); q64(o + 0x20, M + 0x400); s.mem_write(M + 0x400, struct.pack("<8f", *[float("nan")] * 8))
    _call(0x1800d5410, 0x1800d552a, (0, o, M + 0x260, M + 0x270))
    lo = get(M + 0x400, 3); x = struct.unpack("<4f", s.reg_read(UC_X86_REG_XMM6).to_bytes(16, "little"))[:3]
    return lo + list(x)

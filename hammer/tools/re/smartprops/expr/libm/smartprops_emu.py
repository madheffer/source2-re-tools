"""smartprops_20261124.dll's own CRT float helpers in unicorn (used by gen_vectors.py).

floorf 0x1800b9ed0, ceilf 0x1800ba0b8 and sqrtf 0x1800ba018 (the function `sqrt` jumps to for x < 0) are plain SSE
code, so unicorn runs them as they are. sqrtf's error path calls the CRT matherr handler 0x1800be958; the handler's
own imports are pointed at `xor eax, eax; ret` stubs (it only raises flags / sets errno), no user _matherr is
installed (as after CRT start-up), and the value it hands back (r8d, 0xffc00000) is read from xmm0.
"""
import os, struct
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, UC_HOOK_MEM_UNMAPPED
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_XMM0, UC_X86_REG_GS_BASE, UC_X86_REG_RIP

STACK, DONE, TEB, IMP = 0x7000_0000, 0x7fff_0000, 0x6000_0000, 0x6300_0000


def smartprops_vectors(bin_dir, unary):
    pe = pefile.PE(os.path.join(bin_dir, "smartprops_20261124.dll"), fast_load=True)
    pe.parse_data_directories()
    base, img = pe.OPTIONAL_HEADER.ImageBase, pe.get_memory_mapped_image()
    u = Uc(UC_ARCH_X86, UC_MODE_64)
    u.mem_map(base, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(base, img)
    u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4")
    u.mem_map(TEB, 0x10000); u.mem_map(IMP, 0x10000); u.mem_write(IMP, b"\x31\xc0\xc3" * (0x10000 // 3))
    u.reg_write(UC_X86_REG_GS_BASE, TEB)
    # 0x1800c1660 (asks whether a user _matherr is installed) decodes 0x180167c48 with the cookie 0x1801524c0: CRT
    # start-up stores the encoded null there, i.e. the cookie itself
    u.mem_write(0x180167c48, bytes(u.mem_read(0x1801524c0, 8)))
    u.mem_write(TEB + 0x30, struct.pack("<Q", TEB))
    n = 0
    for d in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):  # every import → `xor eax, eax; ret`
        for imp in d.imports:
            u.mem_write(imp.address, struct.pack("<Q", IMP + 3 * n)); n += 1

    def bad(uc, access, addr, size, value, data):
        raise RuntimeError("unmapped access %x at rip %x" % (addr, uc.reg_read(UC_X86_REG_RIP)))
    u.hook_add(UC_HOOK_MEM_UNMAPPED, bad)

    def call(addr, xbits):
        sp = STACK + 0x10_0000 - 0x1000 - 8
        u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
        u.reg_write(UC_X86_REG_XMM0, xbits)
        u.emu_start(addr, DONE)
        return u.reg_read(UC_X86_REG_XMM0) & 0xffffffff

    xs = unary(-10, 10, (0.5, 1.0, 2.0 ** 23, 2.0 ** 24))
    out = {}
    for name, addr in (("floorf", 0x1800b9ed0), ("ceilf", 0x1800ba0b8), ("sqrtf", 0x1800ba018)):
        rows = [(x, call(addr, x)) for x in xs]
        out[name] = {"addr": "0x%x" % addr, "args": 1, "v": "".join("%08x%08x" % r for r in rows)}
    return out

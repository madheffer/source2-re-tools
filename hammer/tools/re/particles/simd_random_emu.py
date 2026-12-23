"""Run particles 20261124's thread random stream in unicorn: the TLS seed FUN_18000d4e0, then 300 draws of
FUN_18036b8d0 (each a float4, range 0..1); writes the lane bits for web/src/features/particle-sim/simd-random.test.ts.

    python simd_random_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

The TEB's TLS array (gs:[0x58]) points at one block; the lane masks DAT_1805e4b80..bb0 the seed blends with are written
as the static init 0x18000d270 leaves them (lane k = mask k).
"""
import json, os, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import *

BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
P = pefile.PE(os.path.join(BIN, "particles_20261124.dll"), fast_load=True)
PB, img = P.OPTIONAL_HEADER.ImageBase, P.get_memory_mapped_image()
STACK, DONE, TEB, TLS = 0x7000_0000, 0x7fff_0000, 0x6000_0000, 0x6100_0000
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(PB, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(PB, img)
u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4")
u.mem_map(TEB, 0x10000); u.mem_map(TLS, 0x10000)
for k in range(4):
    u.mem_write(0x1805e4b80 + 16 * k, b"".join(struct.pack("<I", 0xffffffff if l == k else 0) for l in range(4)))
# every TLS index points at the same block
u.mem_write(TEB + 0x58, struct.pack("<Q", TEB + 0x1000))
u.mem_write(TEB + 0x1000, struct.pack("<Q", TLS) * 64)
u.reg_write(UC_X86_REG_GS_BASE, TEB)


def call(fn, rcx=0, lo=0.0, hi=1.0):
    """FUN_18036b8d0 is RandomFloat(lo = xmm1, hi = xmm2): lo + (hi − lo)·v; lo 0, hi 1 give v itself."""
    sp = STACK + 0x10_0000 - 0x1000 - 8
    u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
    u.reg_write(UC_X86_REG_RCX, rcx)
    u.reg_write(UC_X86_REG_XMM1, struct.unpack("<I", struct.pack("<f", lo))[0])
    u.reg_write(UC_X86_REG_XMM2, struct.unpack("<I", struct.pack("<f", hi))[0])
    u.emu_start(fn, DONE)


call(0x18000d4e0)
table = list(struct.unpack("<220I", u.mem_read(TLS + 0x110, 55 * 16)))
draws = []
for i in range(300):
    call(0x18036b8d0, TLS + 0x110)
    draws.append(list(struct.unpack("<4I", u.reg_read(UC_X86_REG_XMM0).to_bytes(16, "little"))))
json.dump({"table": table, "draws": draws}, open(sys.argv[1], "w"))
print(len(table), len(draws))

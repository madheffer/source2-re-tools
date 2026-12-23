"""Run hammer.dll 20261112's sRGB conversions with tier0 20261112's V_powf (the CRT powf it jumps to) in unicorn.

    python srgb_powf_emu.py <out.json> [fma]

- 0x180bfdbe0(float out[3], byte in[3]): every byte 0..255 (three per call);
- 0x180bfdda0(float x): x = every float bit pattern in [0.0031308, 1] stepped by 97 ulps, plus the ends.
hammer's import slot for V_powf (0x18169d7d8) is pointed at tier0's export (V_powf 0x1800081a0 → jmp 0x1802e5260),
tier0 mapped at a relocated base. `fma`: tier0's flag at 0x1803ab28c (cmp at 0x1802e5270, the CRT's FMA3 switch) is
set to 1, else 0. Output: {"bytes": [256 float bits], "lin": [[x bits, y bits], ...]}.
"""
import json, os, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import *

BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
H = pefile.PE(os.path.join(BIN, "hammer_20261112.dll"), fast_load=True)
T = pefile.PE(os.path.join(BIN, "tier0_20261112.dll"), fast_load=False)
HB = H.OPTIONAL_HEADER.ImageBase
TB = 0x2_0000_0000
T.relocate_image(TB)
himg, timg = H.get_memory_mapped_image(), T.get_memory_mapped_image()
STACK, DONE, SCR = 0x7000_0000, 0x7fff_0000, 0x6000_0000
IAT_POWF = 0x18169d7d8
V_POWF = 0x1800081a0 - 0x180000000 + TB
FMA_FLAG = 0x1803ab28c - 0x180000000 + TB

u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(HB, (len(himg) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(HB, himg)
u.mem_map(TB, (len(timg) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(TB, timg)
u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4"); u.mem_map(SCR, 0x1000)
u.mem_write(IAT_POWF, struct.pack("<Q", V_POWF))
u.mem_write(FMA_FLAG, struct.pack("<I", 1 if "fma" in sys.argv[2:] else 0))

fbits = lambda f: struct.unpack("<I", struct.pack("<f", f))[0]
ffrom = lambda b: struct.unpack("<f", struct.pack("<I", b))[0]


def call(fn, rcx=0, rdx=0, xmm0=None):
    sp = STACK + 0x10_0000 - 0x1000 - 8
    u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
    u.reg_write(UC_X86_REG_RCX, rcx); u.reg_write(UC_X86_REG_RDX, rdx)
    if xmm0 is not None: u.reg_write(UC_X86_REG_XMM0, xmm0)
    u.emu_start(fn, DONE)


out = {"bytes": [], "lin": []}
for b0 in range(0, 256, 3):
    trio = [b0, min(b0 + 1, 255), min(b0 + 2, 255)]
    u.mem_write(SCR + 0x100, bytes(trio))
    call(0x180bfdbe0, SCR, SCR + 0x100)
    got = struct.unpack("<3I", u.mem_read(SCR, 12))
    for b, g in zip(trio, got):
        if len(out["bytes"]) == b: out["bytes"].append(g)
lo, hi = fbits(0.0031308), fbits(1.0)
xs = list(range(lo, hi, 97)) + [lo, lo + 1, hi]
for xb in xs:
    call(0x180bfdda0, xmm0=xb)
    out["lin"].append([xb, u.reg_read(UC_X86_REG_XMM0) & 0xffffffff])
json.dump(out, open(sys.argv[1], "w"))
print(len(out["bytes"]), len(out["lin"]))

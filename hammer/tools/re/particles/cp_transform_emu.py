"""Run particles_20261124.dll's FUN_18036ab70 (a CP 3x4 times a point, 0x18035ebd0) and FUN_18035e720 (angles through a
3x4: AngleMatrix 0x18035c290, the product, MatrixAngles 0x18035e410) in unicorn on random float inputs. The tier0
imports V_sincosf / V_atan2f are hooked: each call's input and the value handed back are recorded, so the JS test can
replay them (web/src/features/particle-sim/cp-transform-f32.test.ts).

    python cp_transform_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)
"""
import json, math, os, random, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, UC_HOOK_CODE
from unicorn.x86_const import *

BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
P = pefile.PE(os.path.join(BIN, "particles_20261124.dll"), fast_load=True)
PB, img = P.OPTIONAL_HEADER.ImageBase, P.get_memory_mapped_image()
STACK, DONE, SCR, STUB = 0x7000_0000, 0x7fff_0000, 0x6000_0000, 0x6100_0000
IAT_SINCOS, IAT_ATAN2 = 0x1804674c8, 0x1804674e0
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(PB, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(PB, img)
u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4"); u.mem_map(SCR, 0x10000)
u.mem_map(STUB, 0x1000); u.mem_write(STUB, b"\xc3" * 0x20)
u.mem_write(IAT_SINCOS, struct.pack("<Q", STUB)); u.mem_write(IAT_ATAN2, struct.pack("<Q", STUB + 0x10))
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
bits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
xf = lambda reg: struct.unpack("<f", (u.reg_read(reg) & 0xffffffff).to_bytes(4, "little"))[0]
calls = []


def hook(uc, addr, size, _):
    if addr == STUB:  # V_sincosf(x, &s, &c)
        x = xf(UC_X86_REG_XMM0); s, c = F(math.sin(x)), F(math.cos(x))
        uc.mem_write(uc.reg_read(UC_X86_REG_RDX), struct.pack("<f", s)); uc.mem_write(uc.reg_read(UC_X86_REG_R8), struct.pack("<f", c))
        calls.append(["s", bits(x), bits(s), bits(c)])
    elif addr == STUB + 0x10:  # V_atan2f(y, x)
        y, x = xf(UC_X86_REG_XMM0), xf(UC_X86_REG_XMM1); r = F(math.atan2(y, x))
        uc.reg_write(UC_X86_REG_XMM0, bits(r))
        calls.append(["a", bits(y), bits(x), bits(r)])


u.hook_add(UC_HOOK_CODE, hook, begin=STUB, end=STUB + 0x20)


def call(fn, rcx=0, rdx=0, r8=0, r9=0, xmm=()):
    sp = STACK + 0x10_0000 - 0x1000 - 8
    u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
    for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)): u.reg_write(r, v)
    for r, v in zip((UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2), xmm): u.reg_write(r, v)
    u.emu_start(fn, DONE)


random.seed(23)
out = {"point": [], "angles": []}
for i in range(300):
    m = [F(random.uniform(-1.5, 1.5)) if k % 4 != 3 else F(random.uniform(-3000, 3000)) for k in range(12)]
    if i % 7 == 0: m[3] = m[7] = m[11] = 0.0
    v = [F(random.uniform(-2000, 2000)) for _ in range(3)]
    u.mem_write(SCR, struct.pack("<12f", *m))
    call(0x18036ab70, SCR, xmm=tuple(bits(x) for x in v))
    out["point"].append({"m": [bits(x) for x in m], "v": [bits(x) for x in v],
                         "out": [u.reg_read(r) & 0xffffffff for r in (UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2)]})
for i in range(300):
    m = [F(random.uniform(-1, 1)) if k % 4 != 3 else 0.0 for k in range(12)]
    a = [F(random.uniform(-360, 360)) for _ in range(3)]
    if i % 10 == 0: a = [F(90.0 if i % 20 else -90.0), a[1], a[2]]  # pitch ±90: the xy ≤ 0.001 branch
    if i % 13 == 0: m = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
    u.mem_write(SCR, struct.pack("<12f", *m)); u.mem_write(SCR + 0x40, struct.pack("<3f", *a))
    calls.clear()
    call(0x18035e720, SCR + 0x80, SCR + 0x40, SCR)
    out["angles"].append({"m": [bits(F(x)) for x in m], "a": [bits(x) for x in a], "calls": list(calls),
                          "out": list(struct.unpack("<3I", u.mem_read(SCR + 0x80, 12)))})
json.dump(out, open(sys.argv[1], "w"))
print({k: len(v) for k, v in out.items()}, "low-xy cases:", sum(1 for c in out["angles"] if sum(1 for k in c["calls"] if k[0] == "a") == 2))

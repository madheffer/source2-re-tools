"""Run particles 20261124's ConstrainDistance kernel FUN_180102680 (with the thread random stream, seeded by
FUN_18000d4e0), MatrixDecompose 0x18035d4d0 and MatrixQuaternion 0x1803602a0 in unicorn; writes the vectors for
web/src/features/particle-sim/constraints-distance.test.ts.

    python constrain_distance_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

Kernel args: (bool *flag, float out[12], float blk[12] (SoA, d written back), float min[4], float min2[4],
float max[4], float max2[4], float C[12] (x4 y4 z4)). The random stream runs on from one seed over all cases, so the
test replays the cases in order with one SimdRandom.
Unicorn's rsqrtps is an exact 1 / sqrt, not the CPU's table estimate, so the kernel's one rsqrtps (0x18010286f,
rsqrtps xmm1, xmm6) is run natively on this machine through a 4-byte stub (Windows only).
"""
import ctypes
import json, os, random, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import *

BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
P = pefile.PE(os.path.join(BIN, "particles_20261124.dll"), fast_load=True)
PB, img = P.OPTIONAL_HEADER.ImageBase, P.get_memory_mapped_image()
STACK, DONE, TEB, TLS, SCR = 0x7000_0000, 0x7fff_0000, 0x6000_0000, 0x6100_0000, 0x6200_0000
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(PB, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(PB, img)
u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4")
u.mem_map(TEB, 0x10000); u.mem_map(TLS, 0x10000); u.mem_map(SCR, 0x10000)
for k in range(4):
    u.mem_write(0x1805e4b80 + 16 * k, b"".join(struct.pack("<I", 0xffffffff if l == k else 0) for l in range(4)))
u.mem_write(TEB + 0x58, struct.pack("<Q", TEB + 0x1000))
u.mem_write(TEB + 0x1000, struct.pack("<Q", TLS) * 64)
u.reg_write(UC_X86_REG_GS_BASE, TEB)
k32 = ctypes.windll.kernel32
k32.VirtualAlloc.restype = ctypes.c_void_p
k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
_stub = k32.VirtualAlloc(None, 4096, 0x3000, 0x40)
_code = bytes([0x0F, 0x10, 0x01, 0x0F, 0x52, 0xC0, 0x0F, 0x11, 0x02, 0xC3])  # movups xmm0,[rcx]; rsqrtps xmm0,xmm0; movups [rdx],xmm0
ctypes.memmove(_stub, _code, len(_code))
_rsq = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(_stub)
_src, _dst = (ctypes.c_uint8 * 16)(), (ctypes.c_uint8 * 16)()


def native_rsqrtps(uc, addr, size, data):
    ctypes.memmove(_src, uc.reg_read(UC_X86_REG_XMM6).to_bytes(16, "little"), 16)
    _rsq(ctypes.addressof(_src), ctypes.addressof(_dst))
    uc.reg_write(UC_X86_REG_XMM1, int.from_bytes(bytes(_dst), "little"))
    uc.reg_write(UC_X86_REG_RIP, addr + size)


from unicorn import UC_HOOK_CODE
assert bytes(u.mem_read(0x18010286f, 3)) == bytes([0x0F, 0x52, 0xCE])
u.hook_add(UC_HOOK_CODE, native_rsqrtps, begin=0x18010286f, end=0x18010286f)
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
SQ = lambda x: float("inf") if x * x > 3.4028234663852886e38 * (1 + 2 ** -25) else F(x * x)


def call(fn, rcx=0, rdx=0, r8=0, r9=0, stack=()):
    sp = STACK + 0x10_0000 - 0x1000 - 8
    if stack: u.mem_write(sp + 0x28, b"".join(struct.pack("<Q", a) for a in stack))
    u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
    for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)): u.reg_write(r, v)
    u.emu_start(fn, DONE)


def put(addr, vals): u.mem_write(addr, struct.pack("<%df" % len(vals), *vals))


call(0x18000d4e0)
random.seed(3)
out = {"kernel": [], "quat": []}
for i in range(400):
    C = [F(random.uniform(-200, 200)) for _ in range(3)]
    kind = i % 4
    mn = F(random.choice([0.0, random.uniform(1, 50), -3.0]))
    mx = F(random.choice([random.uniform(5, 100), 3.4028234663852886e38]))
    pts = []
    for l in range(4):
        r = random.random()
        if kind == 0 and r < 0.4: p = list(C)  # on the centre: d2 = 0
        else:
            s = random.choice([0.5, 10, 80, 300])
            p = [F(C[k] + random.uniform(-s, s)) for k in range(3)]
        pts.append(p)
    blk = [pts[l][k] for k in range(3) for l in range(4)]
    put(SCR, [0.0] * 12)                     # out
    put(SCR + 0x40, blk)                     # blk
    put(SCR + 0x80, [mn] * 4); put(SCR + 0x90, [SQ(mn)] * 4)
    put(SCR + 0xa0, [mx] * 4); put(SCR + 0xb0, [SQ(mx)] * 4)
    put(SCR + 0xc0, [C[0]] * 4 + [C[1]] * 4 + [C[2]] * 4)
    u.mem_write(SCR + 0x100, bytes([1 if mn > 0 else 0]))
    call(0x180102680, SCR + 0x100, SCR, SCR + 0x40, SCR + 0x80, stack=(SCR + 0x90, SCR + 0xa0, SCR + 0xb0, SCR + 0xc0))
    res = list(struct.unpack("<12I", u.mem_read(SCR, 48)))
    out["kernel"].append({"C": C, "min": mn, "max": mx, "blk": blk, "out": res})
for i in range(300):
    # a CP frame: rotation rows from random angles, columns scaled, position
    import math
    a, b, c = (random.uniform(-math.pi, math.pi) for _ in range(3))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    R = [[ca * cb, ca * sb * sc - sa * cc, ca * sb * cc + sa * sc], [sa * cb, sa * sb * sc + ca * cc, sa * sb * cc - ca * sc], [-sb, cb * sc, cb * cc]]
    sc3 = [random.choice([1.0, random.uniform(0.2, 3)]) for _ in range(3)]
    m = []
    for r in range(3): m += [F(R[r][0] * sc3[0]), F(R[r][1] * sc3[1]), F(R[r][2] * sc3[2]), F(random.uniform(-500, 500))]
    if i % 50 == 0: m = [1.0, 0, 0, 3.0, 0, 1.0, 0, 4.0, 0, 0, 1.0, 5.0]
    put(SCR, m)
    call(0x18035d4d0, SCR + 0x100, SCR, SCR + 0x200)
    call(0x1803602a0, SCR + 0x200)
    q = list(struct.unpack("<4I", u.reg_read(UC_X86_REG_XMM0).to_bytes(16, "little")))
    out["quat"].append({"m": m, "q": q})
json.dump(out, open(sys.argv[1], "w"))
print({k: len(v) for k, v in out.items()})

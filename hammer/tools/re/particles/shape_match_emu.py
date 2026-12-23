"""Run particles 20261124's shape-matching math in unicorn on random float inputs; writes the vectors for
web/src/features/particle-sim/constraints-shape.test.ts.

    python shape_match_emu.py <out.json>     (HAMMER_BINARIES = the folder holding particles_20261124.dll)

centroid 0x18036b3b0(SoA xyz blocks, n) -> x, y, z in xmm0, xmm1, xmm2 (vectorcall); fit 0x18036ae50(init, &cInit, cur, &cCur, n, out 3x4, 0);
The centroid runs in unicorn; the fit runs natively (Windows): its cosf / sinf 0x180438880 / 0x180438d80 take the FMA3
path (libm flag 0x1806569ac = 1, as on every CPU the editor runs on) and unicorn has no FMA. The dll is mapped with
LoadLibraryEx(DONT_RESOLVE_DLL_REFERENCES): no imports, no DllMain; the 4-lane masks DAT_1805e45d0 the loops blend with
(built at run time) and the identity quaternion DAT_18065c890 (static init 0x180001000 copies 0x1805347c0 = 0, 0, 0, 1)
are written in.
"""
import ctypes
import json, os, random, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import *

BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
P = pefile.PE(os.path.join(BIN, "particles_20261124.dll"), fast_load=True)
PB, pimg = P.OPTIONAL_HEADER.ImageBase, P.get_memory_mapped_image()
STACK, DONE, SCR = 0x7000_0000, 0x7fff_0000, 0x6000_0000
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(PB, (len(pimg) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(PB, pimg)
u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4"); u.mem_map(SCR, 0x100000)
MASKS = b"".join(struct.pack("<I", 0xffffffff if l < k else 0) for k in range(4) for l in range(4))  # [k] keeps lanes < k
u.mem_write(0x1805e45d0, MASKS)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.LoadLibraryExW.restype = ctypes.c_void_p
k32.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
k32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)]
NB = k32.LoadLibraryExW(os.path.abspath(os.path.join(BIN, "particles_20261124.dll")), None, 1)
assert NB, ctypes.get_last_error()
na = lambda a: NB + a - PB
old = ctypes.c_uint32()
for a, data in ((0x1805e45d0, MASKS), (0x1806569ac, struct.pack("<I", 1)), (0x18065c890, struct.pack("<4f", 0, 0, 0, 1))):
    k32.VirtualProtect(na(a), len(data), 0x40, ctypes.byref(old)); ctypes.memmove(na(a), data, len(data))
ROT = ctypes.CFUNCTYPE(ctypes.c_uint64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)(na(0x18036c1c0))
FIT = ctypes.CFUNCTYPE(ctypes.c_uint64, *([ctypes.c_void_p] * 4), ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p)(na(0x18036ae50))




def soa_buf(pts):
    nb = (len(pts) + 3) // 4
    buf = (ctypes.c_float * (nb * 12 + 4))()
    for i, p in enumerate(pts):
        b, l = divmod(i, 4)
        for k in range(3): buf[b * 12 + k * 4 + l] = p[k]
    return buf


F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
fb = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]


def cvec():
    return b"".join(u.reg_read(r).to_bytes(16, "little")[:4] for r in (UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2)) + bytes(4)


def call(fn, rcx=0, rdx=0, r8=0, r9=0, stack=()):
    sp = STACK + 0x10_0000 - 0x1000
    sp -= 8
    if stack: u.mem_write(sp + 0x28, b"".join(struct.pack("<Q", a) for a in stack))
    u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
    for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)): u.reg_write(r, v)
    u.emu_start(fn, DONE)


def soa(addr, pts):
    """xyz triples -> 4-lane SoA blocks (x4, y4, z4), dead lanes 0."""
    nb = (len(pts) + 3) // 4
    buf = [0.0] * (nb * 12)
    for i, p in enumerate(pts):
        b, l = divmod(i, 4)
        for k in range(3): buf[b * 12 + k * 4 + l] = p[k]
    u.mem_write(addr, struct.pack("<%df" % len(buf), *buf))


random.seed(5)
out = {"centroid": [], "fit": [], "rot": []}
for i in range(200):
    A = [F(random.uniform(-1e4, 1e4)) for _ in range(9)]
    q0 = [F(random.uniform(-1, 1)) for _ in range(4)] if i % 2 else [0.0, 0.0, 0.0, 1.0]
    a, q, r = (ctypes.c_float * 9)(*A), (ctypes.c_float * 4)(*q0), (ctypes.c_uint32 * 4)()
    ROT(ctypes.addressof(a), ctypes.addressof(r), ctypes.addressof(q), 1 + i % 20)
    out["rot"].append({"A": A, "q": q0, "iters": 1 + i % 20, "out": list(r)})
for i in range(120):
    n = 3 + (i % 13)
    init = [[F(random.uniform(-300, 300)) for _ in range(3)] for _ in range(n)]
    # the current shape: init rotated + moved + jittered
    a, b, c = (random.uniform(-3, 3) for _ in range(3))
    import math
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    t = [random.uniform(-500, 500) for _ in range(3)]
    jit = random.choice([0, 0.01, 5])
    cur = []
    for p in init:
        x, y, z = p
        x, y = ca * x - sa * y, sa * x + ca * y
        y, z = cb * y - sb * z, sb * y + cb * z
        cur.append([F(x + t[0] + random.uniform(-jit, jit)), F(y + t[1] + random.uniform(-jit, jit)), F(z + t[2] + random.uniform(-jit, jit))])
    if i % 17 == 0: cur = [list(p) for p in init]
    soa(SCR, init); soa(SCR + 0x10000, cur)
    call(0x18036b3b0, SCR, n)
    ci = cvec()
    call(0x18036b3b0, SCR + 0x10000, n)
    cc = cvec()
    out["centroid"].append({"p": init, "out": list(struct.unpack("<3I", ci[:12]))})
    bi, bc = soa_buf(init), soa_buf(cur)
    vi, vc, res = (ctypes.c_float * 4).from_buffer_copy(ci), (ctypes.c_float * 4).from_buffer_copy(cc), (ctypes.c_uint32 * 12)()
    FIT(ctypes.addressof(bi), ctypes.addressof(vi), ctypes.addressof(bc), ctypes.addressof(vc), n, ctypes.addressof(res), None)
    m = list(res)
    out["fit"].append({"init": init, "cur": cur, "out": list(m)})
json.dump(out, open(sys.argv[1], "w"))
print({k: len(v) for k, v in out.items()})

"""Run hammer.dll 20261112's FUN_180c182c0 (a path node's tangent) and 0x180bfcfa0 / 0x180bfcfe0 (3x4 rotate /
transform) in unicorn on random float inputs; writes the vectors for web/src/features/paths/path-curve-f32.test.ts.

    python path_tangent_emu.py <out.json>     (HAMMER_BINARIES = the folder holding hammer_20261112.dll)
"""
import json, os, random, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import *

BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
H = pefile.PE(os.path.join(BIN, "hammer_20261112.dll"), fast_load=True)
HB, himg = H.OPTIONAL_HEADER.ImageBase, H.get_memory_mapped_image()
STACK, DONE, SCR = 0x7000_0000, 0x7fff_0000, 0x6000_0000
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(HB, (len(himg) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(HB, himg)
u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4"); u.mem_map(SCR, 0x10000)
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
fb = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]


def call(fn, rcx=0, rdx=0, r8=0, r9=0, stack=(), xmm=()):
    sp = STACK + 0x10_0000 - 0x1000
    sp -= 8
    if stack: u.mem_write(sp + 0x28, b"".join(struct.pack("<Q", a) for a in stack))
    u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
    for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)): u.reg_write(r, v)
    for r, v in zip((UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3), xmm): u.reg_write(r, v)
    u.emu_start(fn, DONE)


def v3(addr, v): u.mem_write(addr, struct.pack("<3f", *v))
def xmm4(v): return int.from_bytes(struct.pack("<4f", *v), "little")


random.seed(11)
rv = lambda s: [F(random.uniform(-s, s)) for _ in range(3)]
out = {"tangent": [], "rotate": [], "transform": []}
for i in range(400):
    kind = i % 5
    a, node, b, st = rv(2000), rv(2000), rv(2000), rv(300)
    if i % 37 == 0: b = list(node)
    if i % 41 == 0: st = [0.0, 0.0, 0.0]
    if i % 43 == 0: st = [F(1e-20), 0.0, 0.0]
    v3(SCR + 0x100, a); v3(SCR + 0x110, node); v3(SCR + 0x120, b); v3(SCR + 0x130, st)
    call(0x180c182c0, SCR, kind, SCR + 0x100, SCR + 0x110, stack=(SCR + 0x120, SCR + 0x130))
    out["tangent"].append({"kind": kind, "a": a, "node": node, "b": b, "stored": st, "out": list(struct.unpack("<3I", u.mem_read(SCR, 12)))})
for i in range(200):
    m = [F(random.uniform(-1.5, 1.5)) for _ in range(9)] + rv(5000)
    rows = [[m[0], m[1], m[2], m[9]], [m[3], m[4], m[5], m[10]], [m[6], m[7], m[8], m[11]]]
    p = rv(4000) + [F(random.uniform(-3, 3))]
    call(0x180bfcfa0, xmm=(xmm4(p), xmm4(rows[0]), xmm4(rows[1]), xmm4(rows[2])))
    r = u.reg_read(UC_X86_REG_XMM0).to_bytes(16, "little")
    out["rotate"].append({"m": [x for row in rows for x in row], "p": p, "out": list(struct.unpack("<3I", r[:12]))})
    call(0x180bfcfe0, xmm=(xmm4(p), xmm4(rows[0]), xmm4(rows[1]), xmm4(rows[2])))
    r = u.reg_read(UC_X86_REG_XMM0).to_bytes(16, "little")
    out["transform"].append({"m": [x for row in rows for x in row], "p": p, "out": list(struct.unpack("<3I", r[:12]))})
json.dump(out, open(sys.argv[1], "w"))
print({k: len(v) for k, v in out.items()})

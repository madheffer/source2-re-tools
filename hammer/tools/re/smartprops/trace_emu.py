"""trace_emu.py -- the smart prop world trace of hammer.dll 20261112 under unicorn, for the bit-exact vectors of
web/src/features/smart-props/world-trace.test.ts (docs/re/SMART_PROPS_HAMMER.md §6.1).

    python trace_emu.py <out.json> [cases]

Each case builds a world (W+0x2de8 = 0, so 0x1809312e0 returns at once) whose raytrace environment (W+0x2bd0) holds
no triangles and one instance-BVH leaf (0x30-byte node: box, +0x20 first, +0x24 end, +0x28 = 0 leaf) over 1..3
instances (0xd0: +0 env, +0x10 the 3x4, +0x40 its inverse by 0x180bfabf0, +0xa0 = 0). Each instance environment has
a single kd leaf (word 3 = leaf at ref 0, count) over its triangle records, each made in place by 0x181397a90 from
[id, a, b, c, flags], its box = the vertices' bounds, +0x28 = INT64_MIN (0x181397ed0), env flags, and the hit object
table (+0xe8 / +0xf0) holding a tag per triangle. Then CMapDocSmartPropEvaluationEvironment vf0 0x1809e5d20(env, ray,
out) runs with ray {start, dir, length, flags}. The lane-mask table 0x18251df40 (.bss) gets lane k's mask at +0x10·k.
rcpps / rsqrtps: the CPU's own estimates (native_estimates; unicorn computes 1/x and 1/sqrt(x) exactly). Windows only.
"""
import ctypes
import json
import math
import os
import random
import struct
import sys

import capstone
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL
from unicorn import x86_const
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RAX,
                               UC_X86_REG_RIP, UC_X86_REG_GS_BASE)

BIN = r"D:/_cursor projects/cs2-hammer-browser/tools/re/binaries"
STACK, STACK_SZ = 0x7000_0000, 0x40_0000
HEAP, HEAP_SZ = 0x1_0000_0000, 0x400_0000
TRAP, DONE = 0x7ffd_0000, 0x7fff_0000


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def fbits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def _estimate(op2):
    """`op2` (0x52 rsqrtps / 0x53 rcpps) of 16 bytes, run natively."""
    k32 = ctypes.windll.kernel32
    k32.VirtualAlloc.restype = ctypes.c_void_p
    k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
    at = k32.VirtualAlloc(None, 4096, 0x3000, 0x40)
    code = bytes([0x0F, 0x10, 0x01, 0x0F, op2, 0xC0, 0x0F, 0x11, 0x02, 0xC3])  # movups xmm0,[rcx]; op; movups [rdx],xmm0
    ctypes.memmove(at, code, len(code))
    fn = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(at)

    def run(b):
        src, dst = (ctypes.create_string_buffer(b, 16), ctypes.create_string_buffer(16))
        fn(ctypes.addressof(src), ctypes.addressof(dst))
        return dst.raw
    return run


def native_estimates(u, img, base, lo, hi):
    """Every rcpps / rsqrtps / rcpss / rsqrtss of lo..hi (register operands; a memory form is refused) goes to the CPU."""
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    reg = lambda n: getattr(x86_const, "UC_X86_REG_" + n.upper())
    n = 0
    for k in range(lo - base, hi - base - 2):
        if img[k] != 0x0F or img[k + 1] not in (0x52, 0x53):
            continue
        at = k - 1 if 0x40 <= img[k - 1] <= 0x4F else k
        at = at - 1 if img[at - 1] == 0xF3 else at
        ins = next(md.disasm(img[at:at + 10], base + at), None)
        if ins is None or ins.mnemonic not in ("rcpps", "rsqrtps", "rcpss", "rsqrtss"):
            continue
        dst, src = ins.op_str.split(", ")
        run, single = _estimate(img[k + 1]), ins.mnemonic.endswith("ss")

        def hook(uc, a, size, _, dst=dst, src=src, run=run, single=single):
            if not src.startswith("xmm"):
                raise RuntimeError("memory operand at %x" % a)
            out = run(uc.reg_read(reg(src)).to_bytes(16, "little"))
            if single:
                out = out[:4] + uc.reg_read(reg(dst)).to_bytes(16, "little")[4:]
            uc.reg_write(reg(dst), int.from_bytes(out, "little"))
            uc.reg_write(UC_X86_REG_RIP, a + size)
        u.hook_add(UC_HOOK_CODE, hook, begin=base + at, end=base + at)
        n += 1
    return n


class Emu:
    def __init__(self):
        pe = pefile.PE(os.path.join(BIN, "hammer_20261112.dll"))
        base = pe.OPTIONAL_HEADER.ImageBase
        img = pe.get_memory_mapped_image()
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        u.mem_map(base, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL)
        u.mem_write(base, img)
        for a, n in ((STACK, STACK_SZ), (HEAP, HEAP_SZ), (TRAP, 0x10000), (DONE, 0x1000)):
            u.mem_map(a, n)
        u.mem_write(TRAP, b"\xf4" * 0x10000)
        u.mem_write(DONE, b"\xf4")
        self.traps = []
        for d in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in d.imports:
                u.mem_write(imp.address, struct.pack("<Q", TRAP + len(self.traps) * 4))
                self.traps.append(d.dll.decode() + "!" + (imp.name.decode() if imp.name else "#%d" % imp.ordinal))
        for k in range(5):  # lane masks
            u.mem_write(0x18251df40 + 16 * k, struct.pack("<4I", *[0xffffffff if j == k else 0 for j in range(4)]))
        # a TEB for __chkstk (gs:[0x10] = the stack limit)
        TEB = 0x7ffe_0000
        u.mem_map(TEB, 0x1000)
        u.mem_write(TEB + 8, struct.pack("<QQ", STACK + STACK_SZ, STACK))
        u.reg_write(UC_X86_REG_GS_BASE, TEB)
        self.brk = HEAP
        # the raytracer, and the world query and its callees
        self.estimates = native_estimates(u, img, base, 0x181380000, 0x1813a0000) + native_estimates(u, img, base, 0x180930000, 0x180932000)

    def reset_heap(self):
        self.brk = HEAP

    def alloc(self, n, data=b""):
        p = (self.brk + 15) & ~15
        self.brk = p + max(n, 16)
        self.u.mem_write(p, data + b"\0" * (max(n, 16) - len(data)))
        return p

    def call(self, fn, rcx=0, rdx=0, r8=0):
        u = self.u
        sp = STACK + STACK_SZ - 0x1000
        u.mem_write(sp, struct.pack("<Q", DONE))
        u.reg_write(UC_X86_REG_RSP, sp)
        u.reg_write(UC_X86_REG_RCX, rcx)
        u.reg_write(UC_X86_REG_RDX, rdx)
        u.reg_write(UC_X86_REG_R8, r8)
        u.emu_start(fn, DONE, count=50_000_000)
        rip = u.reg_read(UC_X86_REG_RIP, UC_X86_REG_GS_BASE)
        if rip != DONE:
            if TRAP <= rip < TRAP + 0x10000:
                raise RuntimeError("import " + self.traps[(rip - TRAP) // 4])
            raise RuntimeError("stopped at %x" % rip)
        return u.reg_read(UC_X86_REG_RAX)

    def floats(self, p, n):
        return list(struct.unpack("<%df" % n, bytes(self.u.mem_read(p, 4 * n))))

    def bits(self, p, n):
        return list(struct.unpack("<%dI" % n, bytes(self.u.mem_read(p, 4 * n))))


def rand_rot(rng):
    q = [rng.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    x, y, z, w = (v / n for v in q)
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def make_case(rng):
    insts = []
    for i in range(rng.randint(1, 3)):
        kind = rng.random()
        if kind < 0.25:
            R, s = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [1, 1, 1]
        else:
            R = rand_rot(rng)
            s = [rng.uniform(0.5, 2)] * 3 if kind < 0.6 else [rng.uniform(0.5, 2) for _ in range(3)]
        t = [rng.uniform(-200, 200) for _ in range(3)]
        M = [f32(R[r][c] * s[c]) if c < 3 else f32(t[r]) for r in range(3) for c in range(4)]
        tris = []
        for k in range(rng.randint(1, 12)):
            c = [rng.uniform(-60, 60) for _ in range(3)]
            p = [[f32(c[j] + rng.uniform(-40, 40)) for j in range(3)] for _ in range(3)]
            fl = rng.choice([0, 0, 0, 2, 1, 0x20, 0x100, 0x1000, 2 | 0x20])
            tris.append({"p": p, "flags": fl})
        insts.append({"M": M, "tris": tris, "envFlags": rng.choice([0, 0, 0, 0x20, 0x4000])})
    # aim at a random triangle's centroid in world space
    it = rng.choice(insts)
    tr = rng.choice(it["tris"])
    cl = [sum(v[j] for v in tr["p"]) / 3 for j in range(3)]
    M = it["M"]
    cw = [M[r * 4] * cl[0] + M[r * 4 + 1] * cl[1] + M[r * 4 + 2] * cl[2] + M[r * 4 + 3] for r in range(3)]
    start = [f32(cw[j] + rng.uniform(-150, 150)) for j in range(3)]
    d = [cw[j] - start[j] + rng.uniform(-5, 5) for j in range(3)]
    if rng.random() < 0.1:
        d = [rng.uniform(-1, 1) for _ in range(3)]
    if rng.random() < 0.05:
        d[rng.randrange(3)] = 0.0
    dist = math.sqrt(sum(x * x for x in d)) or 1
    length = f32(rng.choice([dist * rng.uniform(0.5, 1.5), 200.0, 32768.0]))
    return {"insts": insts, "start": start, "dir": [f32(x) for x in d], "length": length,
            "flags": rng.randrange(128)}


def run_case(e, c):
    e.reset_heap()
    u = e.u
    W = e.alloc(0x2e20)
    env = W + 0x2bd0
    u.mem_write(env, struct.pack("<I3f3f", 0, 3.4028234663852886e38, 3.4028234663852886e38, 3.4028234663852886e38,
                                 -3.4028234663852886e38, -3.4028234663852886e38, -3.4028234663852886e38))
    u.mem_write(env + 0x28, struct.pack("<Q", 0x8000000000000000))
    out_insts = []
    inst_ptrs = []
    lo, hi = [1e30] * 3, [-1e30] * 3
    for ii, it in enumerate(c["insts"]):
        recs, tags = [], []
        bmin, bmax = [3.4e38] * 3, [-3.4e38] * 3
        for ti, t in enumerate(it["tris"]):
            raw = struct.pack("<10fI", 0.0, *t["p"][0], *t["p"][1], *t["p"][2], t["flags"]) + b"\0" * 4
            p = e.alloc(0x30, raw)
            e.call(0x181397a90, rcx=p)
            rec = bytes(u.mem_read(p, 0x30))
            fl = struct.unpack("<11f", rec[:44])
            if not all(math.isfinite(x) for x in fl[:4] + fl[5:11]):
                continue
            recs.append(rec)
            tags.append(0x1000 * (ii + 1) + ti)
            for v in t["p"]:
                for j in range(3):
                    bmin[j] = min(bmin[j], v[j])
                    bmax[j] = max(bmax[j], v[j])
        n = len(recs)
        ce = e.alloc(0x200)
        u.mem_write(ce, struct.pack("<I3f3f", it["envFlags"], *bmin, *bmax))
        u.mem_write(ce + 0x28, struct.pack("<Q", 0x8000000000000000))
        u.mem_write(ce + 0x60, struct.pack("<I", n))
        node = e.alloc(16, struct.pack("<II", 3, n))
        u.mem_write(ce + 0x68, struct.pack("<Q", node))
        u.mem_write(ce + 0x80, struct.pack("<II", 16, 0xffff))
        tri_arr = e.alloc(0x30 * max(n, 1), b"".join(recs))
        chunks = e.alloc(16, struct.pack("<QQ", 0, tri_arr))
        u.mem_write(ce + 0x88, struct.pack("<II", 1, 1))
        u.mem_write(ce + 0x90, struct.pack("<Q", chunks))
        refs = e.alloc(4 * max(n, 1), struct.pack("<%dI" % n, *range(n)))
        u.mem_write(ce + 0xa8, struct.pack("<Q", refs))
        objs = e.alloc(8 * max(n, 1), struct.pack("<%dQ" % n, *tags))
        u.mem_write(ce + 0xe8, struct.pack("<I", n))
        u.mem_write(ce + 0xf0, struct.pack("<Q", objs))
        Mp = e.alloc(0x30, struct.pack("<12f", *it["M"]))
        Ip = e.alloc(0x30)
        e.call(0x180bfabf0, rcx=Mp, rdx=Ip)
        inv = e.bits(Ip, 12)
        inst = e.alloc(0xd0)
        u.mem_write(inst, struct.pack("<Q", ce))
        u.mem_write(inst + 0x10, struct.pack("<12f", *it["M"]))
        u.mem_write(inst + 0x40, bytes(u.mem_read(Ip, 0x30)))
        inst_ptrs.append(inst)
        out_insts.append({"inv": inv, "tags": tags, "recs": [list(struct.unpack("<12I", r)) for r in recs]})
        # world box of the instance (loose) for the BVH node
        M = it["M"]
        for cx in range(8):
            q = [bmax[0] if cx & 1 else bmin[0], bmax[1] if cx & 2 else bmin[1], bmax[2] if cx & 4 else bmin[2]]
            for r in range(3):
                w = M[r * 4] * q[0] + M[r * 4 + 1] * q[1] + M[r * 4 + 2] * q[2] + M[r * 4 + 3]
                lo[r] = min(lo[r], w - 1)
                hi[r] = max(hi[r], w + 1)
    bvh = e.alloc(0x30, struct.pack("<3f4x3f4xiiB", *lo, *hi, 0, len(inst_ptrs), 0))
    u.mem_write(env + 0x158, struct.pack("<I", 1))
    u.mem_write(env + 0x160, struct.pack("<Q", bvh))
    u.mem_write(env + 0x178, struct.pack("<Q", e.alloc(8 * len(inst_ptrs), struct.pack("<%dQ" % len(inst_ptrs), *inst_ptrs))))
    sp_env = e.alloc(16, struct.pack("<QQ", 0, W))
    ray = e.alloc(0x20, struct.pack("<3f3ffI", *c["start"], *c["dir"], c["length"], c["flags"]))
    out = e.alloc(0x20)
    r = e.call(0x1809e5d20, rcx=sp_env, rdx=ray, r8=out) & 0xff
    pos, nrm = e.bits(out, 3), e.bits(out + 12, 3)
    obj = struct.unpack("<Q", bytes(u.mem_read(out + 0x18, 8)))[0]
    return {"hit": r, "pos": pos, "normal": nrm, "obj": obj, "insts": out_insts}


def main():
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    rng = random.Random(20261221)
    e = Emu()
    cases = []
    hits = 0
    for _ in range(n):
        c = make_case(rng)
        c["out"] = run_case(e, c)
        hits += c["out"]["hit"]
        cases.append(c)
    json.dump(cases, open(sys.argv[1], "w"))
    print("cases", n, "hits", hits)


if __name__ == "__main__":
    main()

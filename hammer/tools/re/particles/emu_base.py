"""Shared unicorn set-up for the particles_20261124.dll constraint harnesses (*_emu.py next to this file).

- the image mapped at its base, a stack, a TEB with one TLS block (the thread random stream), the runtime-filled
  lane masks (0x1805e45d0 lanes < k, 0x1805e4b80 lane k) and the identity quaternion 0x18065c890;
- `native_sse(addr, op_bytes, src_reg, dst_reg)`: runs one rsqrtps / rcpps natively (unicorn computes both exactly,
  the CPU from a table) through a stub (Windows only);
- `hook_import(slot, fn)`: points an IAT slot at a `ret` and runs `fn(uc)` there (fmodf, sqrtf …);
- a fake particle collection (`Collection`) with the fields the constraints read.
"""
import re, ctypes, math, os, struct
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, UC_HOOK_CODE
from unicorn.x86_const import *

BIN = os.environ.get("HAMMER_BINARIES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "binaries")
P = pefile.PE(os.path.join(BIN, "particles_20261124.dll"), fast_load=True)
PB, img = P.OPTIONAL_HEADER.ImageBase, P.get_memory_mapped_image()
STACK, DONE, TEB, TLS, SCR, HEAP, IMP = 0x7000_0000, 0x7fff_0000, 0x6000_0000, 0x6100_0000, 0x6200_0000, 0x5000_0000, 0x6300_0000
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(PB, (len(img) + 0xfff) & ~0xfff, UC_PROT_ALL); u.mem_write(PB, img)
u.mem_map(STACK, 0x10_0000); u.mem_map(DONE, 0x1000); u.mem_write(DONE, b"\xf4")
u.mem_map(TEB, 0x10000); u.mem_map(TLS, 0x10000); u.mem_map(SCR, 0x10000); u.mem_map(HEAP, 0x100_0000)
u.mem_map(IMP, 0x1000); u.mem_write(IMP, b"\xc3" * 0x1000)
for k in range(5):
    u.mem_write(0x1805e45d0 + 16 * k, b"".join(struct.pack("<I", 0xffffffff if l < k else 0) for l in range(4)))
for k in range(4):
    u.mem_write(0x1805e4b80 + 16 * k, b"".join(struct.pack("<I", 0xffffffff if l == k else 0) for l in range(4)))
u.mem_write(0x18065c890, struct.pack("<4f", 0, 0, 0, 1))
u.mem_write(TEB + 0x58, struct.pack("<Q", TEB + 0x1000))
u.mem_write(TEB + 0x1000, struct.pack("<Q", TLS) * 64)
u.reg_write(UC_X86_REG_GS_BASE, TEB)

F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
U32 = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]

k32 = ctypes.windll.kernel32
k32.VirtualAlloc.restype = ctypes.c_void_p
k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
_stubs = k32.VirtualAlloc(None, 4096, 0x3000, 0x40)
_nstub = [0]
_src, _src2, _dst = (ctypes.c_uint8 * 16)(), (ctypes.c_uint8 * 16)(), (ctypes.c_uint8 * 16)()
XMM = [getattr(__import__("unicorn.x86_const", fromlist=["x"]), "UC_X86_REG_XMM%d" % i) for i in range(16)]


def native_sse(addr, op2, src, dst):
    """Run `op2` (0x52 rsqrtps / 0x53 rcpps) natively at `addr` (the instruction is checked) from xmm`src` into xmm`dst`."""
    rex = (0x40 | (4 if dst >= 8 else 0) | (1 if src >= 8 else 0))
    want = (bytes([rex]) if rex != 0x40 else b"") + bytes([0x0F, op2, 0xC0 | ((dst & 7) << 3) | (src & 7)])
    have = bytes(u.mem_read(addr, len(want)))
    assert have == want, (hex(addr), have.hex(), want.hex())
    code = bytes([0x0F, 0x10, 0x01, 0x0F, op2, 0xC0, 0x0F, 0x11, 0x02, 0xC3])
    at = _stubs + 16 * _nstub[0]; _nstub[0] += 1
    ctypes.memmove(at, code, len(code))
    fn = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(at)

    def hook(uc, a, size, data):
        ctypes.memmove(_src, uc.reg_read(XMM[src]).to_bytes(16, "little"), 16)
        fn(ctypes.addressof(_src), ctypes.addressof(_dst))
        uc.reg_write(XMM[dst], int.from_bytes(bytes(_dst), "little"))
        uc.reg_write(UC_X86_REG_RIP, a + size)
    u.hook_add(UC_HOOK_CODE, hook, begin=addr, end=addr)
    hook.fn = fn
    _keep.append(hook)


_keep = []
_nimp = [0]


def native_dpps():
    """Run every dpps of the dll natively: the processor adds (x + y) + (z + w), unicorn's core the four in turn, which
    differs in the last bit now and then."""
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    md, stubs, n = Cs(CS_ARCH_X86, CS_MODE_64), {}, 0
    names = {f"xmm{i}": i for i in range(16)}
    text = bytes(u.mem_read(0x180001000, 0x465ae0))

    def stub(imm):
        if imm not in stubs:
            # movups xmm0, [rcx]; movups xmm1, [rdx]; dpps xmm0, xmm1, imm; movups [r8], xmm0; ret
            code = bytes([0x0F, 0x10, 0x01, 0x0F, 0x10, 0x0A, 0x66, 0x0F, 0x3A, 0x40, 0xC1, imm, 0x41, 0x0F, 0x11, 0x00, 0xC3])
            at = _stubs + 2048 + 32 * len(stubs)
            ctypes.memmove(at, code, len(code))
            stubs[imm] = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(at)
        return stubs[imm]

    for m in re.finditer(rb"\x66[\x40-\x4f]?\x0f\x3a\x40", text):
        x = next(md.disasm(text[m.start():m.start() + 16], 0x180001000 + m.start()), None)
        if x is None or x.mnemonic != "dpps": continue
        dst, src, imm = [t.strip() for t in x.op_str.rsplit(",", 2)]

        at = re.fullmatch(r"xmmword ptr \[(\w+)(?: ([+-]) (0x[0-9a-f]+|\d+))?\]", src)
        mem = at and (getattr(__import__("unicorn.x86_const", fromlist=["x"]), "UC_X86_REG_" + at[1].upper()), int(at[3] or "0", 0) * (-1 if at[2] == "-" else 1))

        def hook(uc, a, size, data, d=names[dst], s=names.get(src), mem=mem, fn=stub(int(imm, 0))):
            if s is None and not mem: raise RuntimeError("dpps from memory at " + hex(a))
            ctypes.memmove(_src, uc.reg_read(XMM[d]).to_bytes(16, "little"), 16)
            ctypes.memmove(_src2, bytes(uc.mem_read((a + size if mem[0] == UC_X86_REG_RIP else uc.reg_read(mem[0])) + mem[1], 16)) if s is None else uc.reg_read(XMM[s]).to_bytes(16, "little"), 16)
            fn(ctypes.addressof(_src), ctypes.addressof(_src2), ctypes.addressof(_dst))
            uc.reg_write(XMM[d], int.from_bytes(bytes(_dst), "little"))
            uc.reg_write(UC_X86_REG_RIP, a + size)
        u.hook_add(UC_HOOK_CODE, hook, begin=x.address, end=x.address)
        _keep.append(hook); n += 1
    return n


def hook_import(slot, fn):
    at = IMP + 16 * _nimp[0]; _nimp[0] += 1
    u.mem_write(slot, struct.pack("<Q", at))
    u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: fn(uc), begin=at, end=at)


def xmm_f(reg, lane=0):
    return struct.unpack("<4f", u.reg_read(XMM[reg]).to_bytes(16, "little"))[lane]


def set_xmm_f(reg, *vals):
    vals = list(vals) + [0.0] * (4 - len(vals))
    u.reg_write(XMM[reg], int.from_bytes(struct.pack("<4f", *vals), "little"))


def fmodf(uc):
    x, y = xmm_f(0), xmm_f(1)
    r = float("nan") if y == 0 or math.isinf(x) or math.isnan(x) or math.isnan(y) else math.fmod(x, y)
    set_xmm_f(0, r)


def call(fn, rcx=0, rdx=0, r8=0, r9=0, stack=()):
    sp = STACK + 0x10_0000 - 0x1000 - 8
    if stack: u.mem_write(sp + 0x28, b"".join(struct.pack("<Q", a) for a in stack))
    u.mem_write(sp, struct.pack("<Q", DONE)); u.reg_write(UC_X86_REG_RSP, sp)
    for r, v in ((UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx), (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)): u.reg_write(r, v)
    u.emu_start(fn, DONE)
    return u.reg_read(UC_X86_REG_RAX)


def put(addr, vals): u.mem_write(addr, struct.pack("<%df" % len(vals), *vals))
def get(addr, n): return list(struct.unpack("<%dI" % n, u.mem_read(addr, 4 * n)))


class Collection:
    """A fake CParticleCollection at HEAP: time (+0x50), CP index map (+0x168) and entries (+0x170, 0xe0 each:
    position +0, forward +0x18, up +0x24, left +0x30), attribute pointers (+0x2d8 + 8·attr) with byte strides
    (+0x460 + attr: blocks of 4 lanes)."""
    BASE, CPS, MAP, ATTRS = HEAP, HEAP + 0x1000, HEAP + 0x800, HEAP + 0x10000

    def __init__(self):
        u.mem_write(self.BASE, bytes(0x800))
        u.mem_write(self.BASE + 0x168, struct.pack("<Q", self.MAP))
        u.mem_write(self.BASE + 0x170, struct.pack("<Q", self.CPS))
        u.mem_write(self.MAP, bytes(range(64)))
        self.next = self.ATTRS

    def time(self, t): put(self.BASE + 0x50, [t])

    def cp(self, i, pos, fw=(1, 0, 0), left=(0, 1, 0), up=(0, 0, 1), prev=None):
        e = self.CPS + 0xe0 * i
        put(e, list(pos)); put(e + 0xc, list(prev or pos)); put(e + 0x18, list(fw)); put(e + 0x24, list(up)); put(e + 0x30, list(left))

    def attr(self, a, rows, vals, pad=0.0):
        """Attribute `a` with `rows` floats per lane-row (3 for vectors, 1 for scalars); vals = per particle."""
        n = len(vals); blocks = (n + 3) // 4
        u.mem_write(self.BASE + 0x2d8 + 8 * a, struct.pack("<Q", self.next))
        u.mem_write(self.BASE + 0x460 + a, bytes([rows * 4]))
        data = [pad] * (blocks * 4 * rows)
        for p, v in enumerate(vals):
            for k in range(rows): data[(p // 4) * 4 * rows + k * 4 + p % 4] = v[k] if rows > 1 else v
        put(self.next, data)
        at = self.next; self.next += len(data) * 4 + 0x100
        return at

    def read_attr(self, at, rows, n):
        raw = get(at, ((n + 3) // 4) * 4 * rows)
        return [[raw[(p // 4) * 4 * rows + k * 4 + p % 4] for k in range(rows)] for p in range(n)]

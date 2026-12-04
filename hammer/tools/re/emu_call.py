"""emu_call.py -- run one function of an archived DLL under unicorn (x86-64, Haswell CPU model) to get
reference values for a port. The image is mapped at its ImageBase (no relocations needed); unresolved
imports land on a page of `ret` bytes; GS points at a zeroed TEB.

  python emu_call.py hammer_20261112.dll --init 0x180058b20:0x180058c60 0x180c05100 f:1.5 f:2 f:3 rdx:4
  python emu_call.py tier0_20261112.dll V_StringToInt32 s:"2abc" i:0 i:0 i:0 i:0x200

Arguments go to rcx/rdx/r8/r9 then the stack (Windows x64); f: floats go to xmm0..3 by position,
s: strings are written to a data page and passed by pointer, rdx:N (rcx/r8/r9) sets a register outside the
positions (static functions with their own convention: fbm3 takes x/y/z in xmm0..2 and octaves in edx). --init runs every function (0xcc-padded,
32-byte aligned) in a range first, e.g. the static initializers that fill .bss constant tables.
Prints rax and xmm0 (as float). Used for the paint noise (FUN_180c05100 / FUN_180c07c00) and
V_StringToInt32 (cs2-hammer-browser docs/re/PAINT.md, MAP_PARTICLES_ANIMATION.md)."""
import os, sys, struct, pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import *
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

def load(dll):
    pe = pefile.PE(paths.binary(dll))
    base = pe.OPTIONAL_HEADER.ImageBase
    mu = Uc(UC_ARCH_X86, UC_MODE_64)
    mu.ctl_set_cpu_model(UC_CPU_X86_HASWELL)
    mu.mem_map(base, (pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff)
    mu.mem_write(base, pe.get_memory_mapped_image())
    mu.mem_map(0x10000, 0x1000000); mu.mem_write(0x10000, bytes([0xc3]) * 0x1000000)
    for a, n in ((0x7000_0000, 0x100000), (0x7100_0000, 0x1000), (0x7200_0000, 0x10000), (0x7300_0000, 0x10000)):
        mu.mem_map(a, n)
    mu.reg_write(UC_X86_REG_GS_BASE, 0x7300_0000)
    return pe, base, mu

STACK, RET, DATA = 0x7000_0000, 0x7100_0000, 0x7200_0000
INT_REGS = (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)

def call(mu, addr, args=()):
    rsp = STACK + 0x80000
    mu.mem_write(rsp, struct.pack('<Q', RET))
    data = DATA
    regs = [a for a in args if a[0] == 'reg']; args = [a for a in args if a[0] != 'reg']
    for _, (name, v) in regs: mu.reg_write(globals()['UC_X86_REG_' + name.upper()], v & 0xffffffffffffffff)
    for i, a in enumerate(args):
        kind, v = a
        if kind == 's':
            mu.mem_write(data, v.encode() + b'\0'); v, kind = data, 'i'; data += len(a[1]) + 16
        if kind == 'f':
            bits = struct.unpack('<I', struct.pack('<f', v))[0]
            if i < 4: mu.reg_write(UC_X86_REG_XMM0 + i, bits)
            else: mu.mem_write(rsp + 8 * (i + 1), struct.pack('<Q', bits))
        elif i < 4: mu.reg_write(INT_REGS[i], v & 0xffffffffffffffff)
        else: mu.mem_write(rsp + 8 * (i + 1), struct.pack('<Q', v & 0xffffffffffffffff))
    mu.reg_write(UC_X86_REG_RSP, rsp)
    mu.emu_start(addr, RET, count=50_000_000)
    x0 = mu.reg_read(UC_X86_REG_XMM0) & 0xffffffff
    return mu.reg_read(UC_X86_REG_RAX), x0

def parse(a):
    k, v = a.split(':', 1)
    if k in ('rcx', 'rdx', 'r8', 'r9', 'edx', 'ecx'): return ('reg', ({'edx': 'rdx', 'ecx': 'rcx'}.get(k, k), int(v, 0)))
    return (k, float(v)) if k == 'f' else (k, v) if k == 's' else ('i', int(v, 0))

if __name__ == '__main__':
    argv = sys.argv[1:]
    dll = argv.pop(0)
    pe, base, mu = load(dll)
    while argv and argv[0] == '--init':
        argv.pop(0); lo, hi = (int(x, 16) for x in argv.pop(0).split(':'))
        for a in range(lo, hi, 0x20):
            if mu.mem_read(a, 1)[0] != 0xcc: call(mu, a)
    fn = argv.pop(0)
    if fn.startswith('0x'): addr = int(fn, 16)
    else: addr = base + next(e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name == fn.encode())
    rax, x0 = call(mu, addr, [parse(a) for a in argv])
    print('rax', hex(rax), 'eax', struct.unpack('<i', struct.pack('<I', rax & 0xffffffff))[0],
          'xmm0', hex(x0), struct.unpack('<f', struct.pack('<I', x0))[0])

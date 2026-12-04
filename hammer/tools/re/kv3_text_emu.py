# kv3_text_emu.py "<KV3 text>": runs tier0 (20261112) LoadKV3Text_NoHeader under unicorn on the text, the way
# Hammer's FGD parser loads a `{ }` metadata block (calls at hammer 0x1806a857d / 0x1806ae5f0), and prints the
# load error, the result saved as JSON and each member's KV3 type / subtype / raw value.
# Example: python kv3_text_emu.py "{a=5 b=1.5 c=TRUE d=99999999999999999999}"
# Findings (2026-12-05): docs/re/MAP_PARTICLES_ANIMATION.md "Model animation"; web/src/lib/kv3/kv3-scalar.ts.
import sys, struct, pefile
from unicorn import *
from unicorn.x86_const import *
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
pe = pefile.PE(paths.binary('tier0_20261112.dll')); base = pe.OPTIONAL_HEADER.ImageBase
mu = Uc(UC_ARCH_X86, UC_MODE_64); mu.ctl_set_cpu_model(UC_CPU_X86_HASWELL)
mu.mem_map(base, (pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff); mu.mem_write(base, pe.get_memory_mapped_image())
STUB, STACK, RET, DATA, TEB, HEAP = 0x6000_0000, 0x7000_0000, 0x7100_0000, 0x7200_0000, 0x7300_0000, 0x1_0000_0000
mu.mem_map(STUB, 0x10000); mu.mem_write(STUB, b'\xc3' * 0x10000)
mu.mem_map(STACK, 0x200000); mu.mem_map(RET, 0x1000); mu.mem_map(DATA, 0x100000); mu.mem_map(TEB, 0x10000)
mu.mem_map(HEAP, 0x4000_0000)
mu.reg_write(UC_X86_REG_GS_BASE, TEB); mu.mem_write(TEB + 0x30, struct.pack('<Q', TEB)); mu.mem_write(TEB + 0x58, struct.pack('<Q', TEB + 0x1000))
names = {}
for k, d in enumerate(pe.DIRECTORY_ENTRY_IMPORT):
    for j, imp in enumerate(d.imports):
        a = STUB + (len(names)) * 8
        names[a] = (imp.name or b'#%d' % imp.ordinal).decode()
        mu.mem_write(imp.address, struct.pack('<Q', a))
heap = [HEAP]; sizes = {}
def alloc(n, zero=True):
    p = (heap[0] + 15) & ~15; heap[0] = p + max(n, 1) + 16; sizes[p] = n
    return p
calls = {}
def hk(uc, addr, size, ud):
    nm = names.get(addr)
    if nm is None: return
    a = [uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)]
    r = 0
    if nm == 'HeapAlloc': r = alloc(a[2])
    elif nm in ('HeapFree', 'VirtualFree', 'VirtualProtect', 'InitializeCriticalSectionAndSpinCount', 'TlsSetValue', 'FlsSetValue', 'SetLastError', 'QueryPerformanceCounter', 'InitializeSRWLock', 'IsProcessorFeaturePresent'): r = 1
    elif nm == 'HeapReAlloc':
        p = alloc(a[3]); old = sizes.get(a[2], 0)
        if a[2] and old: uc.mem_write(p, bytes(uc.mem_read(a[2], min(old, a[3]))))
        r = p
    elif nm == 'HeapSize': r = sizes.get(a[2], 0)
    elif nm in ('GetProcessHeap', 'HeapCreate'): r = 0x1234
    elif nm == 'VirtualAlloc': r = alloc((a[1] + 0xfff) & ~0xfff) & ~0xfff if False else ((alloc(a[1] + 0x1000) + 0xfff) & ~0xfff)
    elif nm in ('GetCurrentThreadId', 'GetCurrentProcessId'): r = 4
    elif nm in ('TlsAlloc', 'FlsAlloc'): r = 1
    calls[nm] = calls.get(nm, 0) + 1
    uc.reg_write(UC_X86_REG_RAX, r)
mu.hook_add(UC_HOOK_CODE, hk, begin=STUB, end=STUB + 0x10000)
def call(addr, args):
    rsp = STACK + 0x100000
    mu.mem_write(rsp, struct.pack('<Q', RET))
    for i, v in enumerate(args):
        if i < 4: mu.reg_write((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)[i], v)
        else: mu.mem_write(rsp + 8 * (i + 1), struct.pack('<Q', v))
    mu.reg_write(UC_X86_REG_RSP, rsp)
    mu.emu_start(addr, RET, count=100_000_000)
    return mu.reg_read(UC_X86_REG_RAX)
exp = {e.name.decode(): base + e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
def put(b):
    p = alloc(len(b) + 1); mu.mem_write(p, b + b'\0'); return p
last = []
def tr(uc, addr, size, ud):
    last.append(addr)
    if len(last) > 40: del last[0]
mu.hook_add(UC_HOOK_CODE, tr)
def bad(uc, access, addr, size, value, ud):
    print('BAD access', hex(addr), 'at', hex(uc.reg_read(UC_X86_REG_RIP)), 'recent', [hex(x) for x in last[-12:]], 'calls', calls)
    return False
mu.hook_add(UC_HOOK_MEM_UNMAPPED, bad)
# fake IMemAlloc at g_pMemAlloc (tier0 0x1803ac458): vtable slots are stubs at STUB+0x8000+8*i
VT = alloc(0x400); OBJ = alloc(0x40); mu.mem_write(OBJ, struct.pack('<Q', VT))
for i in range(128): mu.mem_write(VT + 8 * i, struct.pack('<Q', STUB + 0x8000 + 8 * i))
mu.mem_write(0x1803ac458, struct.pack('<Q', OBJ))
slotlog = {}
def mh(uc, addr, size, ud):
    i = (addr - STUB - 0x8000) // 8
    a = [uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)]
    slotlog[i] = slotlog.get(i, 0) + 1
    r = 0
    if i in MEM: r = MEM[i](a)
    else: print('memalloc slot', hex(i * 8), [hex(x) for x in a])
    uc.reg_write(UC_X86_REG_RAX, r)
def realloc(p, n):
    q = alloc(n); old = sizes.get(p, 0)
    if p and old: mu.mem_write(q, bytes(mu.mem_read(p, min(old, n))))
    return q
MEM = {0x68 // 8: lambda a: alloc(a[2]), 0: lambda a: alloc(a[1]), 1: lambda a: alloc(a[1]), 2: lambda a: realloc(a[1], a[2]), 3: lambda a: 0}
mu.hook_add(UC_HOOK_CODE, mh, begin=STUB + 0x8000, end=STUB + 0x8400)

# ---- the probe
kv = alloc(0x100); err = alloc(0x40); mu.mem_write(kv, struct.pack('<Q', 5))
gen = put(b'generic'); kid = alloc(0x20)
mu.mem_write(kid, struct.pack('<Q', gen) + bytes.fromhex('7c161274e9069846aff2e63eb59037e7'))
text = put(sys.argv[1].encode())
ok = call(exp['?LoadKV3Text_NoHeader@@YA_NPEAVKeyValues3@@PEAVCUtlString@@PEBDAEBUKV3ID_t@@2I@Z'], [kv, err, text, kid, put(b''), 0])
ep = struct.unpack('<Q', bytes(mu.mem_read(err, 8)))[0]
print('err', bytes(mu.mem_read(ep, 300)).split(b'\0')[0] if ep else None)
print('load', ok & 0xff)
out = alloc(0x40); err2 = alloc(0x40)
ok2 = call(exp['?SaveKV3AsJSON@@YA_NPEBVKeyValues3@@PEAVCUtlString@@1@Z'], [kv, err2, out])
p = struct.unpack('<Q', bytes(mu.mem_read(out, 8)))[0]
print('json', ok2 & 0xff, bytes(mu.mem_read(p, 600)).split(b'\0')[0].decode() if p else None)
Q = lambda a: struct.unpack('<Q', bytes(mu.mem_read(a, 8)))[0]
h = Q(kv); print('root type', (h >> 2) & 0xf, hex(h))
t = Q(kv + 8); cnt = struct.unpack('<i', bytes(mu.mem_read(t + 4, 4)))[0]
arr = t + 0x18
if mu.mem_read(t + 0x15, 1)[0]: arr = Q(arr)
vals = arr + ((cnt * 4 + 7) & ~7)
TYPES = {1: 'null', 2: 'bool', 3: 'int64', 4: 'uint64', 5: 'double', 6: 'string', 7: 'blob', 8: 'array', 9: 'table'}
for i in range(cnt):
    m = Q(vals + 8 * i); hh = Q(m)
    print(i, TYPES.get((hh >> 2) & 0xf), 'subtype', hex((hh >> 10) & 0xff), 'raw', hex(Q(m + 8)), struct.unpack('<d', struct.pack('<Q', Q(m + 8)))[0])

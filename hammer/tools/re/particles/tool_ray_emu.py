"""The tool scenes' ray query (CParticleSystemQuery_ToolScene vf 0x80) run on the dll's own code: vectors for
web/src/features/particle-sim/tool-scene-query.test.ts. assetpreview_20261124.dll 0x1806eb6d0, four lanes a call; its lane masks
(0x182de6520..) are filled by the start-up initialiser 0x180008bb0, which runs first.
  HAMMER_BINARIES=<dir of the dlls> python tool_ray_emu.py <calls> <seed> <out.json>
"""
import json, os, random, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP

pe = pefile.PE(os.path.join(os.environ['HAMMER_BINARIES'], 'assetpreview_20261124.dll'), fast_load=True)
base, img = pe.OPTIONAL_HEADER.ImageBase, bytes(pe.get_memory_mapped_image())
mu = Uc(UC_ARCH_X86, UC_MODE_64)
mu.mem_map(base, (max(len(img), pe.OPTIONAL_HEADER.SizeOfImage) + 0xffff) & ~0xffff)
mu.mem_write(base, img)
mu.mem_map(0x10000, 0x20000)
RAY, FROM, TO, OUT, SP, END = 0x12000, 0x13000, 0x13100, 0x14000, 0x28000, 0x2f000

def call(fn):
    mu.mem_write(SP, struct.pack('<Q', END))
    mu.reg_write(UC_X86_REG_RSP, SP)
    mu.emu_start(fn, END)

def floats(a, n=4): return struct.unpack(f'<{n}f', mu.mem_read(a, 4 * n))
def f32(v): return struct.unpack('<f', struct.pack('<f', v))[0]

call(0x180008bb0)
r = random.Random(int(sys.argv[2]))
SPECIAL = [0.0, -0.0, 1.0, -1.0, 1e-30, -1e-30, 1e30, 5.0]
def value(): return f32(r.choice(SPECIAL) if r.random() < .25 else r.uniform(-200, 200))
cases = []
for _ in range(int(sys.argv[1])):
    o, d = ([[value() for _ in range(4)] for _ in range(3)] for _ in range(2))
    end = [f32(r.choice([3.4028234663852886e38, abs(value()), 1.0, abs(value()) / 50])) for _ in range(4)]
    for i in range(3):
        mu.mem_write(RAY + 16 * i, struct.pack('<4f', *o[i]))
        mu.mem_write(RAY + 48 + 16 * i, struct.pack('<4f', *d[i]))
    mu.mem_write(FROM, bytes(16))
    mu.mem_write(TO, struct.pack('<4f', *end))
    mu.mem_write(SP + 0x28, struct.pack('<QQI', TO, OUT, 0xffffffff))
    mu.reg_write(UC_X86_REG_RCX, 0); mu.reg_write(UC_X86_REG_RDX, 0)
    mu.reg_write(UC_X86_REG_R8, RAY); mu.reg_write(UC_X86_REG_R9, FROM)
    call(0x1806eb6d0)
    n = [floats(OUT + 16 * i) for i in range(3)]
    hit, dist = struct.unpack('<4i', mu.mem_read(OUT + 0x30, 16)), floats(OUT + 0x40)
    cases += [dict(o=[v[l] for v in o], d=[v[l] for v in d], end=end[l], hit=hit[l] != -1, n=[v[l] for v in n], dist=dist[l]) for l in range(4)]
json.dump(cases, open(sys.argv[3], 'w'), separators=(',', ':'))
print(len(cases), 'cases,', sum(c['hit'] for c in cases), 'hits')

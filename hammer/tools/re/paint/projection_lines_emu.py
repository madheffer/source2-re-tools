"""What the Texture Projection tool draws, hammer.dll 20261112 in unicorn: 0x180b65430 (plane) up to its polyline call
0x1814170f0, 0x180b65190 (cylinder) through 0x181413be0 up to the mesh builder's vf 0x20. Vectors for
web/src/features/texture-projection/projection-lines.ts.

python tools/re/paint/projection_lines_emu.py   (writes web/src/features/texture-projection/projection-lines.vectors.json)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import R, e, fresh, method, skip, u  # noqa: E402
from hammer_emu import f32  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_RAX, UC_X86_REG_RDX  # noqa: E402

r = random.Random(9)
bits = lambda p, n: list(struct.unpack("<%dI" % n, e.read(p, 4 * n)))
got = []
skip(0x18141FDB0)


def poly(uc, *_):
    got.append(bits(R(uc, UC_X86_REG_R8), 3 * R(uc, UC_X86_REG_RDX)))
    e._ret(uc)


def verts(uc):  # (builder, vertices of 0x38 bytes, count)
    p = R(uc, UC_X86_REG_RDX)
    got.append(bits(p, 3) + bits(p + 0x38, 3))


VERTS = method(verts)


def builder(uc, *_):
    vt = e.put(struct.pack("<5Q", 0, 0, 0, 0, VERTS))
    uc.reg_write(UC_X86_REG_RAX, e.put(struct.pack("<Q", vt)))
    e._ret(uc)


u.hook_add(UC_HOOK_CODE, poly, begin=0x1814170F0, end=0x1814170F0)
u.hook_add(UC_HOOK_CODE, builder, begin=0x18141CF60, end=0x18141CF60)
out = []
for k in range(6):
    fresh()
    m = e.put(bytes(64))
    e.call(0x180BF5070, [e.putf(*[f32(r.uniform(-170, 170)) for _ in range(3)]), m])
    o = [f32(r.uniform(-3000, 3000)) for _ in range(3)]
    for i in range(3):
        u.mem_write(m + 12 + 16 * i, struct.pack("<f", o[i]))
    s = [f32(r.uniform(-200, 200)) for _ in range(3)] + [f32(r.uniform(1, 700)) for _ in range(3)]
    ctx = e.put(bytes(0x400))
    c = dict(m=bits(m, 12), s=s)
    got.clear()
    e.call(0x180B65430, [ctx, m, 0, e.putf(*s)])
    c["plane"] = got[0]
    got.clear()
    e.call(0x180B65190, [ctx, m, 0, e.putf(*s)])
    assert len(got) == 64
    # the polyline: each pair's second point, after the first pair's first
    c["circles"] = [got[h][:3] + [v for g in got[h:h + 32] for v in g[3:]] for h in (0, 32)]
    assert all(got[h + i][3:] == got[h + i + 1][:3] for h in (0, 32) for i in range(31))
    out.append(c)
dst = os.path.join(HERE, "..", "..", "..", "web", "src", "features", "texture-projection", "projection-lines.vectors.json")
json.dump(out, open(dst, "w", newline="\n"), separators=(",", ":"))
print("cases", len(out))

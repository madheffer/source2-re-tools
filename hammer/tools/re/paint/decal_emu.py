"""COverlayHelper's decal 0x1807f0580, hammer.dll 20261112 in unicorn up to g_pMeshSystem vf 0x80, for
web/src/features/decals/decal-box.ts. The entity's keys (0x1808373e0, 0x1808378e0) and the texture lookup are replaced
by the case's data; the frame is AngleMatrix 0x180bf51f0.

python tools/re/paint/decal_emu.py   (writes web/src/features/decals/decal-box.vectors.json; floats as float32 bits)
"""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_env import R, e, fresh, imp, method, skip, u  # noqa: E402
from hammer_emu import f32, fbits  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP, UC_X86_REG_XMM0, UC_X86_REG_XMM2  # noqa: E402

r = random.Random(5)
pick = lambda a, b: f32(r.uniform(a, b))
bits = lambda p, n: list(struct.unpack("<%dI" % n, e.read(p, 4 * n)))
IAT = {i.name.decode(): i.address for d in e.pe.DIRECTORY_ENTRY_IMPORT for i in d.imports if i.name}
W = {}


def mock(addr, fn):
    def h(uc, *_):
        x = fn(uc)
        if x is not None:
            uc.reg_write(UC_X86_REG_RAX, x)
        e._ret(uc)
    u.hook_add(UC_HOOK_CODE, h, begin=addr, end=addr)


def text(uc, p):
    b = bytes(uc.mem_read(p, 64))
    return b[:b.index(0)].decode()


def number(uc):
    k = text(uc, R(uc, UC_X86_REG_RDX))
    v = fbits(f32(float(W["keys"][k]))) if k in W["keys"] else uc.reg_read(UC_X86_REG_XMM2) & 0xFFFFFFFF
    uc.reg_write(UC_X86_REG_XMM0, v)


def key(uc):
    k = text(uc, R(uc, UC_X86_REG_RDX))
    return e.put(W["keys"][k].encode() + b"\0") if k in W["keys"] else 0


def scan(uc):
    q = lambda k: struct.unpack("<Q", uc.mem_read(uc.reg_read(UC_X86_REG_RSP) + 8 * k, 8))[0]
    for p, v in zip((R(uc, UC_X86_REG_R8), R(uc, UC_X86_REG_R9), q(5)), text(uc, R(uc, UC_X86_REG_RCX)).split()):
        uc.mem_write(p, struct.pack("<f", float(v)))
    return 3


mock(0x18081FD60, lambda uc: W["ent"])
mock(0x181595064, lambda uc: W["ent"])
mock(0x1808373E0, key)
mock(0x1808378E0, number)
mock(0x1801B81B0, lambda uc: 0)
skip(0x1807F0180)
u.mem_write(IAT["V_atofloat32"], struct.pack("<Q", e._stub(lambda uc: (uc.reg_write(UC_X86_REG_XMM0, fbits(f32(float(text(uc, R(uc, UC_X86_REG_RCX)))))), e._ret(uc)))))
imp(IAT["V_sscanf"], scan)
imp(IAT["V_atoi"], lambda uc: 0)
MATRIX = method(lambda uc: uc.mem_write(R(uc, UC_X86_REG_RDX), W["m"]) or R(uc, UC_X86_REG_RDX))
out = []


def capture(uc):
    p = R(uc, UC_X86_REG_RDX)
    W["got"] = (bits(p, 12), bits(p + 0x3C, 4))
    return 1


CAPTURE = method(capture)
MESH = 0x182737D20  # g_pMeshSystem
e.img = e.read(e.base, len(e.img))
for k in range(16):
    fresh()
    ang, o = [pick(-180, 180) for _ in range(3)], [pick(-4000, 4000) for _ in range(3)]
    keys = {n: repr(round(r.uniform(4, 600), 3)) for n in ("width", "height", "depth") if r.random() < 0.8}
    keys.update({n: repr(round(r.uniform(0, 1), 4)) for n in ("centeru", "centerv") if r.random() < 0.6})
    if k % 4:
        keys["rendercolor"] = "%d %d %d" % tuple(r.randrange(256) for _ in range(3))
    t = e.put(bytes(64))
    e.call(0x180BF51F0, [e.putf(*ang), e.putf(*o), t])
    W.update(keys=keys, m=e.read(t, 48))
    W["ent"] = e.put(struct.pack("<Q", e.put(struct.pack("<21Q", *([0] * 20 + [MATRIX])))) + bytes(0x200))
    vec = e.put(struct.pack("<IIQII", 0, 0, e.put(bytes(64)), 8, 0))
    helper = bytearray(0x200)
    struct.pack_into("<IQ", helper, 0xBC, 1, e.put(struct.pack("<4Q", 0, 0, 0, vec)))
    ctx = bytearray(0x400)
    struct.pack_into("<Q", ctx, 0x28, 1)
    struct.pack_into("<12f", ctx, 0x9C, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)
    sysp = struct.pack("<Q", e.put(struct.pack("<Q", e.put(struct.pack("<17Q", *([0] * 16 + [CAPTURE]))))))
    u.mem_write(MESH, sysp)
    e.call(0x1807F0580, [e.put(bytes(helper)), e.put(bytes(ctx))])
    out.append(dict(origin=o, props=dict(keys, angles=" ".join(repr(a) for a in ang)), m=W["got"][0], color=W["got"][1]))
with open(os.path.join(HERE, "..", "..", "..", "web", "src", "features", "decals", "decal-box.vectors.json"), "w", newline="\n") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
print(len(out), "cases")

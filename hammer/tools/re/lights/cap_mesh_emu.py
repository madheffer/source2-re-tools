"""FUN_180a392b0 (hammer.dll 20261112: a cone light's influence cap) in unicorn with tier0's own V_sinf / V_cosf; rewrites the
`caps` (and the 180 degree case's `every9`) of web/src/lib/lights/volume-meshes.vectors.json, whose earlier values came from a
harness with Python's sine and cosine. Args: the json file [write]."""
import json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hammer_emu import HammerEmu, f32  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9  # noqa: E402

box = {}
reg = lambda uc, r: uc.reg_read(r)  # noqa: E731


def ret(uc, v=0):
    uc.reg_write(UC_X86_REG_RAX, v)
    box["e"]._ret(uc)


def calc(uc):  # (allocated, grow, needed, bytes): any count >= needed does; doubled here
    n = reg(uc, UC_X86_REG_R8) & 0xffffffff
    ret(uc, max(n, 2 * (reg(uc, UC_X86_REG_RCX) & 0xffffffff), 16))


def alloc(uc):  # (old, external, bytes, old bytes)
    old, n, was = reg(uc, UC_X86_REG_RCX), reg(uc, UC_X86_REG_R8), reg(uc, UC_X86_REG_R9)
    p = box["e"].malloc(n)
    if old and was:
        uc.mem_write(p, bytes(uc.mem_read(old, min(was, n))))
    ret(uc, p)


free = lambda uc: ret(uc)  # noqa: E731
e = box["e"] = HammerEmu(extra={b"UtlVectorMemory_CalcNewAllocationCount": calc, b"UtlVectorMemory_Alloc": alloc, b"MemAlloc_FreeFunc": free},
                         data={b"g_pMemAlloc": 0})
# g_pMemAlloc -> object -> vtable: slot 1 is Alloc(size), the others do nothing (frees)
vt = e.put(struct.pack("<QQ", e._stub(free), e._stub(lambda uc: ret(uc, e.malloc(reg(uc, UC_X86_REG_RDX))))) + struct.pack("<Q", e._stub(free)) * 30)
obj = e.put(struct.pack("<Q", vt))
glob = e.put(struct.pack("<Q", obj))
for d in e.pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports:
        if i.name == b"g_pMemAlloc":
            e.u.mem_write(i.address, struct.pack("<Q", glob))
e.img = bytes(e.u.mem_read(e.base, len(e.img)))
e.heap_keep = e.brk


def cap(angle):
    e.fresh()
    p = e.put(b"\0" * 0x80)
    e.call(0x180a392b0, (p,), xmm={1: angle})
    vec = lambda o: (struct.unpack("<i", e.read(p + o, 4))[0], struct.unpack("<Q", e.read(p + o + 8, 8))[0])  # noqa: E731
    raw = e.read(p, 0x80)
    (nv, pv), (nt, pt), (ne, pe) = [vec(o) for o in (0x18, 0x30, 0x48)]
    verts = [e.readf(pv + 12 * k, 3) for k in range(nv)]
    idx = lambda n, q: list(struct.unpack("<%dH" % n, e.read(q, 2 * n)))  # noqa: E731
    return {"thr": struct.unpack("<f", raw[:4])[0], "verts": verts, "tris": idx(nt, pt), "edges": idx(ne, pe)}


d = json.load(open(sys.argv[1]))
D = f32(0.017453292)
# the constructor 0x180a376b0's 61 entries by threshold; it adds the apex, its triangles and edges after this function
table = sorted((c["thr"], a) for a in [f32(f32(3 * (k + 1)) * D) for k in range(60)] + [f32(1.5707964)] for c in [cap(a)])
print("thresholds equal:", sum(t == f32(w) for (t, _), w in zip(table, d["thresholds"])), "of", len(table))
for c in d["caps"]:
    m, w = cap(f32(f32(90 if c["index"] == 30 else 3) * D)), c["mesh"]
    n = len(m["verts"])
    assert n == len(w["verts"]) - 1 and m["tris"] == w["tris"][:len(m["tris"])] and m["edges"] == w["edges"][:len(m["edges"])]
    print("cap", c["index"], "vertices changed", sum([f32(y) for y in b] != a for a, b in zip(m["verts"], w["verts"])), "of", n)
    w["verts"][:n] = m["verts"]
for c in d["cases"]:
    cut = min(0, c["cut"]) if float(c["keys"].get("shape", 0)) and c["cut"] >= 0 else c["cut"]
    pick = [a for t, a in table if t <= f32(cut)]
    if c["kind"] != "sphere" or not pick:
        continue
    v = (cap(pick[-1])["verts"] + [[0, 0, 0]])
    assert len(v) == c["counts"][0]
    print(c["cls"], c["keys"], "changed", sum([f32(y) for y in b] != a for a, b in zip(v[::9], c["every9"])))
    c["every9"] = v[::9]
if len(sys.argv) > 2:
    json.dump(d, open(sys.argv[1], "w", newline="\n"), separators=(",", ":"))

"""C_OP_RenderBlobs out of particles_20261124.dll in unicorn, for web/src/features/particle-render/blob-inputs.test.ts: the whole draw
0x1802dc1d0 (inputs, material variables, the farthest-first order) with the surface manager's 0x180012cf0 behind it, up to
the two buffers it uploads and the constants it sets. The harness is implicit_emu.py's.

    python blobs_emu.py <out.json> [rounds] [seed]      (environment as for implicit_emu.py)
    node implicit_dxbc.mjs <programs> <out.json> <meshes.json> [max bricks]    the compute program's (0) triangles
"""
from implicit_emu import *

BLOBS, BLOB_CONSTANTS = 0x1802dc1d0, 0xbd3aab81
SET = X + 0xa000  # the material variables' attribute block, from the free list 0x18065bc70
hook_import(0x180467300, rax(SET)); hook_import(0x180467308, lambda uc: None)
hooked(0x1802bda00, lambda uc: None)
VEC[0] = lambda uc: (consts.setdefault("vars", []).append([tok(uc), *get(uc.reg_read(UC_X86_REG_R8), 4)]) if uc.reg_read(UC_X86_REG_RCX) == SET + 0x10
                               else consts.__setitem__(tok(uc), get(uc.reg_read(UC_X86_REG_R8), 4 if tok(uc) == BLOB_CONSTANTS else 3)))

# past the constants of both renderers (0x1800122f0 only looks one up) on to the field's own, which the draw's function object sets
STOPS[0] = False


def on(uc, a, size, data):
    if a == STOP: uc.reg_write(UC_X86_REG_RSP, uc.reg_read(UC_X86_REG_RSP) + 8); uc.reg_write(UC_X86_REG_RAX, X + 0xb000); uc.reg_write(UC_X86_REG_RIP, 0x180014ab2)
    else: END[0] = True; uc.emu_stop()


for spot in (STOP, 0x180014ad8): u.hook_add(UC_HOOK_CODE, on, begin=spot, end=spot)


def blobs(i):
    u.mem_write(Collection.ATTRS, bytes(0x8_0000)); u.mem_write(LAYER + 0x10, bytes(12)); u.mem_write(OBJ, bytes(0x1000)); u.mem_write(MGR, bytes(0x500)); u.mem_write(TINT + 12, b"\0")
    c, at, w = world(); B, cur = c.BASE, w["cur"]
    last = R.choice([1, 2, 3, 5, 9, 17, 33, 34, 60, 90]) if i % 6 else R.choice([150, 300]); spread = R.choice([2, 10, 25, 25, 80])
    w.update(first=0, n=last)
    cur[0] = [[uni(-spread, spread), uni(-spread, spread), uni(-spread / 3, spread / 3)] for _ in range(last)]
    for p in range(last):
        if R.random() < 0.1: cur[0][p] = list(R.choice(cur[0]))  # equal keys
    for a in (8, 11, 2, 21): cur[a] = (cur[a] * last)[:last]
    for a in (1, 7, 16): cur[a] = [uni(0, 1) for _ in range(last)]
    for a in (3, 4, 12, 13, 9, 20, 39, 40): cur[a] = [uni(0, 4) for _ in range(last)]
    cur[6] = [[uni(0, 1) for _ in range(3)] for _ in range(last)]
    for a in cur: at[a] = c.attr(a, 3 if a in VECS else 1, cur[a])
    i32(at[11], *cur[11])
    i32(B + 0x74, last, (last + 3) // 4); u64(B + 0x208, MAT); u64(B + 0x1c8, X + 0x6000); u64(B + 0x150, 0); w["values"] = 0; put(B + 0x40, [w["time"]] * 4)
    put(B + 0x58, [w["time"]]); u64(B + 0x2a0, 0)
    k = [uni(0.3, 2), uni(-0.2, 2), uni(0.2, 1.8)]; w["cps"][2][0] = k
    c.cp(2, *w["cps"][2][:4])
    for j, p in enumerate(w["cps"]): put(X + 0x6000 + 0x60 * j, p[0])
    eye = [uni(-300, 300) for _ in range(3)]; put(LAYER + 0x10, eye); u64(CTX + 0x48, B)
    u64(OBJ, vtable_of("C_OP_RenderBlobs")); byte(OBJ + 0x1b8, 1); seed_thread(); H.heap[0] = HEAP + 0x60_0000; top[0] = BIG
    lit = lambda o, v: fix(o, v) if R.random() < 0.8 else fin(o)
    cut = R.choice([3.3, uni(2, 12), uni(2, 12), 0.009, 0.0]) if i % 9 == 4 else uni(2, 12)
    f = dict(m_cubeWidth=lit(0x230, uni(0.8, 3)), m_cutoffRadius=lit(0x3a8, cut), m_renderRadius=lit(0x520, R.choice([uni(0.2, 1.1) * cut, 1.3, 0.005]) if i % 5 == 3 else uni(0.2, 1.1) * cut),
             m_nVertexCountKb=whole(0x698, R.choice([0, 170, 500, 5000])), m_nIndexCountKb=whole(0x69c, R.choice([0, 287, 1000, 9000])), m_nScaleCP=whole(0x6a0, R.choice([-1, -1, 2])))
    bias = R.choice([0.0, 0.0, uni(-20, 20)]); f["VisibilityInputs"] = dict(m_flCameraBias=bias); put(TINT, [1.0, 1.0, bias])
    names = [R.choice([0, 1, 3, 4, 6, 7]) for _ in range(R.choice([0, 0, 1, 3]))]; scales = [uni(-2, 2) for _ in names]
    i32(OBJ + 0x6a8, len(names)); u64(OBJ + 0x6b0, X + 0x9000); i32(OBJ + 0x6c0, len(names)); u64(OBJ + 0x6c8, X + 0x9200)
    for j, (a, s) in enumerate(zip(names, scales)): i32(X + 0x9000 + 16 * j + 8, a); put(X + 0x9000 + 16 * j + 12, [s]); i32(X + 0x9200 + 4 * j, 100 + j)
    f["m_MaterialVars"] = [dict(m_strVariable=f"$V{j}", m_nVariableField=a, m_flScale=s) for j, (a, s) in enumerate(zip(names, scales))]
    for o in (0x230, 0x3a8, 0x520): i32(OBJ + o + 0x88, 0xc0)
    i32(TINT + 0xc0, *[1234] * 0xd0)
    byte(CV + 0x58, 0); i32(MGR + 0x3f0, 1 << 30); i32(MGR + 0x400, 1 << 30); u64(MGR + 0x3b8, 0); i32(MGR + 0x3d0, 0x30000); i32(MGR + 0x3e0, 0x40000)
    uploads.clear(); consts.clear(); END[0] = False
    counter = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0]
    call(BLOBS, OBJ, CTX)
    r = dict(eye=eye, fields=f, **w, drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - counter, vars=[v[1:] for v in consts.get("vars", [])])
    r["cur"] = {a: v for a, v in cur.items() if a in {0, 1, 3, 4, 6, 7, 8, 11}}
    if not END[0]: return dict(r, out=None)
    if len(uploads[0]) > LIMIT[0]: return blobs(i)
    d, l = (list(struct.unpack("<%dI" % (len(b) // 4), b)) for b in uploads)
    return dict(r, out=dict(single=1, kb=consts["kb"], constants=consts[BLOB_CONSTANTS], threshold=consts[0x9bf76cd8][0], brick=consts[BRICK], origin=consts[ORIGIN], size=consts[SIZE], step=consts[STEP], dispatch=d, list=l))


if __name__ == "__main__":
    a = sys.argv; R.seed(int(a[3]) if len(a) > 3 else 20261224); cases, err = [], {}
    for i in range(int(a[2]) if len(a) > 2 else 24):
        try: cases.append(blobs(i))
        except Exception as e: s = f"{e!r} rip {u.reg_read(UC_X86_REG_RIP):x}"; err[s] = err.get(s, 0) + 1
    json.dump(dict(cases=cases), open(a[1], "w"), separators=(",", ":")); done = [c["out"] for c in cases if c["out"]]
    print(len(cases), "cases", len(done), "drawn", sum(d["brick"] == 8 for d in done), "in bricks of 8", sum(len(d["dispatch"]) // 2 for d in done), "bricks", err or "")

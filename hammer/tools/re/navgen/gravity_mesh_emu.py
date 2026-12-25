"""Run hammer.dll 20261112's gravity mesh pieces in unicorn (docs/re/NAV_TOOL.md §8 WP2, gather/gravity-mesh.ts):
the tinybvh build 0x181409c70 (PrepareBuild 0x18140ae00 with a 16-byte vertex slice, then the single worker build
0x181408960(bvh, 0, 0)), the query 0x180bc6880 (radius 500) and the gravity 0x180bc9030, on a 0x258-byte shift
object whose BVH fields (+0x138..) are set as the ctor 0x180bc70f0 sets them.

    python gravity_mesh_emu.py <cases.json> <out.json>
cases: [{"v": [x,y,z,...], "t": [i,j,k,...], "n": [x,y,z,...] (per vertex), "q": [[x,y,z], ...]}]
out:   [{"used": n, "nodes": [8 uint32 per node, bits], "perm": [...], "frag": [8 uint32 per triangle, bits],
         "hits": [[hit, tri, x,y,z bits], ...], "g": [[x,y,z bits], ...]}]
"""
import json, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402

U32 = lambda b, n: list(struct.unpack("<%dI" % n, b))


def vec(u, obj, off, ptr, n):
    u.mem_write(obj + off, struct.pack("<iiQi", n, 0, ptr, n))


def run(case):
    e = weld_emu.Emu()
    u = e.u
    # the BVH's allocation callbacks: 0x180bca260 → _aligned_malloc 0x1815a1900, 0x180bca250 → _aligned_free 0x1815a18e4
    u.hook_add(weld_emu.UC_HOOK_CODE, lambda uc, a, s, d: e.ret(uc, e.malloc(uc.reg_read(weld_emu.UC_X86_REG_RCX))),
               begin=0x1815a1900, end=0x1815a1900)
    u.hook_add(weld_emu.UC_HOOK_CODE, lambda uc, a, s, d: e.ret(uc, 0), begin=0x1815a18e4, end=0x1815a18e4)
    warn = weld_emu.T0_EXPORTS["Warning"]
    u.hook_add(weld_emu.UC_HOOK_CODE, lambda uc, a, s, d: e.ret(uc, 0), begin=warn, end=warn)
    v, t, nrm = case["v"], case["t"], case["n"]
    nv, ni = len(v) // 3, len(t)
    sh = e.put(b"\0" * 0x258)
    u.mem_write(sh + 0x138, struct.pack("<H", 0x101))
    u.mem_write(sh + 0x140, struct.pack("<QQQi", 0x180bca260, 0x180bca250, 0, 1))
    u.mem_write(sh + 0x16c, struct.pack("<ff", 1.0, 1.0))
    u.mem_write(sh + 0x178, struct.pack("<i", 8))
    u.mem_write(sh + 0x200, struct.pack("<H", 0x100))
    p12 = e.put(struct.pack("<%df" % len(v), *v))
    p16 = e.put(b"".join(struct.pack("<4f", v[3 * i], v[3 * i + 1], v[3 * i + 2], 0) for i in range(nv)))
    pi = e.put(struct.pack("<%di" % ni, *t))
    pn = e.put(struct.pack("<%df" % len(nrm), *nrm))
    vec(u, sh, 0x108, p12, nv)
    vec(u, sh, 0xf0, p16, nv)
    vec(u, sh, 0xd8, pi, ni)
    vec(u, sh, 0x120, pn, nv)
    e.call(0x181409c70, sh + 0x138, p16, pi, ni // 3)
    bvh = sh + 0x138
    used = struct.unpack("<I", u.mem_read(bvh + 0x28, 4))[0]
    nodes_p = struct.unpack("<Q", u.mem_read(bvh + 0xb0, 8))[0]
    perm_p = struct.unpack("<Q", u.mem_read(bvh + 0x88, 8))[0]
    frag_p = struct.unpack("<Q", u.mem_read(bvh + 0xc0, 8))[0]
    nodes = U32(u.mem_read(nodes_p, 32 * used), 8 * used)
    perm = U32(u.mem_read(perm_p, 4 * (ni // 3)), ni // 3)
    frag = U32(u.mem_read(frag_p, 32 * (ni // 3)), 8 * (ni // 3))
    hits, g = [], []
    out = e.put(b"\0" * 16)
    tri = e.put(b"\0" * 8)
    q = e.put(b"\0" * 16)
    for p in case["q"]:
        u.mem_write(q, struct.pack("<3f", *p))
        u.mem_write(out, struct.pack("<3f", 0, 0, 0))
        u.mem_write(tri, struct.pack("<i", -1))
        e.call(0x180bc6880, bvh, q, 0, out, stack=(tri,), xmm={weld_emu.UC_X86_REG_XMM2: 500.0})
        hit = u.reg_read(weld_emu.UC_X86_REG_RAX) & 0xff
        hits.append([hit, struct.unpack("<i", u.mem_read(tri, 4))[0]] + U32(u.mem_read(out, 12), 3))
        e.call(0x180bc9030, sh, out, q)
        g.append(U32(u.mem_read(out, 12), 3))
    return {"used": used, "nodes": nodes, "perm": perm, "frag": frag, "hits": hits, "g": g}


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    res = [run(c) for c in cases]
    json.dump(res, open(sys.argv[2], "w"))
    for c, r in zip(cases, res):
        print(len(c["t"]) // 3, "tris", r["used"], "nodes", sum(h[0] for h in r["hits"]), "hits of", len(r["hits"]))

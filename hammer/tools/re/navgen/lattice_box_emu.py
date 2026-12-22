"""hammer.dll 20261112's 0x1808f3140 (a mesh's local box and its box in a frame, CMapMeshBase vf91 / vf188) in unicorn,
under an active deformer: the expected outputs of web/src/features/deformers/lattice-box.ts and node-bounds-f32.ts.

    python lattice_box_emu.py web/src/features/deformers/lattice-box.vectors.json

Three calls are answered here, everything else is Hammer's own code (0x180bf88a0, 0x180bfa9b0, the 0.0005 widening,
0x180c1f750 with 0x180c27ea0 / 0x180c1fe90): vf 0xa0 (the node's frame), 0x1808bfb10 (the four box corners, given) and
0x1809dcac0 (the lattice). Lattices as lattice_deform_emu.py.
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lattice_deform_emu as L  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import *  # noqa: E402

F, R = L.F, L.R
BOUNDS = 0x1808f3140


def matrix(scale=1.0):
    M = L.rot(L.quat())
    return [F(M[r][c] * scale) if c < 3 else F(R.uniform(-200, 200)) for r in range(3) for c in range(4)]


def main(path):
    out = []
    st = {}
    e = L.weld_emu.Emu()
    L.hook_dpps(e)
    u = e.u

    def frame(uc, a, s, d):
        uc.mem_write(uc.reg_read(UC_X86_REG_RDX), struct.pack("<12f", *st["frame"]))
        e.ret(uc, uc.reg_read(UC_X86_REG_RDX))

    def boxes(uc, a, s, d):
        sp = uc.reg_read(UC_X86_REG_RSP)
        ptrs = [uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9),
                struct.unpack("<Q", bytes(uc.mem_read(sp + 0x28, 8)))[0]]
        for p, v in zip(ptrs, st["in"]):
            uc.mem_write(p, struct.pack("<3f", *v))
        e.ret(uc, 0)

    code = e.put(b"\x90" * 16)
    u.hook_add(UC_HOOK_CODE, frame, begin=code, end=code)
    u.hook_add(UC_HOOK_CODE, boxes, begin=0x1808bfb10, end=0x1808bfb10)
    u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: e.ret(uc, st["lattice"]), begin=0x1809dcac0, end=0x1809dcac0)
    vt = e.put(struct.pack("<Q", code) * 0x20)
    node = e.put(struct.pack("<Q", vt) + bytes(0x800))
    for i in range(48):
        c = L.case()
        del c["verts"], c["obj"]
        if i % 12 == 5:
            c["counts"][R.randint(0, 2)] = 0  # an invalid lattice leaves the points
        if i % 12 == 7:
            c["size"][R.randint(0, 2)] = 0.0
        P = e.put(bytes(0x80))
        flat = lambda a: struct.pack("<%df" % (3 * len(a)), *[v for p in a for v in p]) if a else b"\0" * 12
        u.mem_write(P, struct.pack("<8f", *c["xf"]))
        u.mem_write(P + 0x20, struct.pack("<3f3ii", *c["size"], *c["counts"], c["mode"]))
        u.mem_write(P + 0x40, struct.pack("<iiQ", len(c["points"]), len(c["points"]), e.put(flat(c["points"]))))
        u.mem_write(P + 0x58, struct.pack("<iiQ", len(c["handles"]), len(c["handles"]), e.put(flat(c["handles"]))))
        lo = [[F(R.uniform(-200, 100)) for _ in range(3)] for _ in range(2)]
        hi = [[F(v + (0.0 if R.random() < 0.15 else R.uniform(0, 200))) for v in b] for b in lo]
        st.update({"frame": matrix(), "in": [lo[0], hi[0], lo[1], hi[1]], "lattice": P if i % 8 != 3 else 0})
        M = matrix()
        o3, o4 = e.put(bytes(24)), e.put(bytes(24))
        e.call(BOUNDS, node, e.put(struct.pack("<12f", *M)), o3, o4)
        rd = lambda p: list(struct.unpack("<6f", bytes(u.mem_read(p, 24))))
        out.append({"lattice": c if st["lattice"] else None, "frame": st["frame"], "M": M, "in": st["in"],
                    "local": rd(o4), "inM": rd(o3)})
    with open(path, "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print("cases", len(out))


if __name__ == "__main__":
    main(sys.argv[1])

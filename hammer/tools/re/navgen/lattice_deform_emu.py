"""hammer.dll 20261112's lattice deformation of points, 0x180c1fde0(lattice, object 3x4, {count, points}, 0, 0) →
0x180c1fe90 (setup 0x180c257b0, grid 0x180c20c60, per point 0x180bfcfe0 / 0x180c20de0 / 0x180bfcfe0), in unicorn: the
expected outputs of web/src/lib/deform/lattice-f32.ts and features/nav-tool/gather/lattice-deform.ts.

    python lattice_deform_emu.py web/src/features/nav-tool/gather/lattice-deform.vectors.json

The lattice is laid out as 0x1809dc900 copies it: +0x00 transform (position, scale, quaternion), +0x20 size,
+0x2c counts, +0x38 mode, +0x40 / +0x48 points (count, pointer), +0x58 / +0x60 handles, +0x70 flip.
Uses weld_emu.py's emulator (hammer + relocated tier0, fake g_pMemAlloc) with rn_emu.py's hardware dpps.
"""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "meshutils"))
import weld_emu  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rnquery"))
import rn_emu  # noqa: E402
import capstone  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402

# unicorn's dpps sums the lanes in another order than the hardware; rn_emu.py's hook does (t0 + t1) + (t2 + t3). Every
# dpps of the math range the chain runs (0x180bf0000-0x180c30000) is hooked.
_CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
_CS.detail = True
_DPPS = [i for i in _CS.disasm(weld_emu.hpe.get_data(0xbf0000, 0x40000), 0x180bf0000) if i.mnemonic == "dpps"]


def hook_dpps(e):
    for i in _DPPS:
        e.u.hook_add(UC_HOOK_CODE, lambda uc, a, sz, ins: rn_emu.Emu._dpps(None, uc, a, sz, ins), begin=i.address,
                     end=i.address, user_data=i)

DEFORM = 0x180c1fde0
F = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
R = random.Random(5)


def quat():
    v = [R.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in v))
    return [F(x / n) for x in v]


def rot(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def case():
    nx, ny, nz = R.randint(1, 4), R.randint(1, 3), R.randint(1, 3)
    mode = R.randint(0, 3)
    size = [F(R.uniform(32, 512)) for _ in range(3)]
    if R.random() < 0.2:
        size = [F(R.choice([64.0, 128.0, 256.0])) for _ in range(3)]
    yz = (ny + 1) * (nz + 1)
    jit = R.choice([0.0, 4.0, 40.0])
    pts = []
    for i in range((nx + 1) * yz):
        r = i % yz
        rest = [i // yz / nx * size[0], (r % (ny + 1)) / ny * size[1], (r // (ny + 1)) / nz * size[2]]
        pts.append([F(v + R.uniform(-jit, jit)) for v in rest])
    hs = [[F(R.uniform(0, s)) for s in size] for _ in range(nx * yz * 2)] if mode == 3 else []
    xf = [F(R.uniform(-500, 500)) for _ in range(3)] + [1.0] + (quat() if R.random() < 0.7 else [0.0, 0.0, 0.0, 1.0])
    oq, s = quat(), R.choice([1.0, 1.0, F(1.5), F(0.5)])
    M = rot(oq)
    obj = [F(M[r][c] * s) if c < 3 else F(R.uniform(-400, 400)) for r in range(3) for c in range(4)]
    verts = [[F(R.uniform(-300, 300)) for _ in range(3)] for _ in range(24)]
    return {"size": size, "counts": [nx, ny, nz], "mode": mode, "points": pts, "handles": hs, "xf": xf,
            "flip": R.random() < 0.3, "obj": obj, "verts": verts}


def run(e, c):
    u = e.u
    L = e.put(bytes(0x80))
    flat = lambda a: struct.pack("<%df" % (3 * len(a)), *[v for p in a for v in p]) if a else b"\0" * 12
    u.mem_write(L, struct.pack("<8f", *c["xf"]))
    u.mem_write(L + 0x20, struct.pack("<3f3ii", *c["size"], *c["counts"], c["mode"]))
    u.mem_write(L + 0x40, struct.pack("<iiQ", len(c["points"]), len(c["points"]), e.put(flat(c["points"]))))
    u.mem_write(L + 0x58, struct.pack("<iiQ", len(c["handles"]), len(c["handles"]), e.put(flat(c["handles"]))))
    u.mem_write(L + 0x70, bytes([1 if c["flip"] else 0]))
    obj = e.put(struct.pack("<12f", *c["obj"]))
    vp = e.put(flat(c["verts"]))
    vec = e.put(struct.pack("<iiQ", len(c["verts"]), len(c["verts"]), vp))
    e.call(DEFORM, L, obj, vec, 0, stack=(0,))
    out = struct.unpack("<%df" % (3 * len(c["verts"])), bytes(u.mem_read(vp, 12 * len(c["verts"]))))
    return [list(out[i:i + 3]) for i in range(0, len(out), 3)]


def main(path):
    res = []
    e = None
    for i in range(160):
        if i % 20 == 0:
            e = weld_emu.Emu()
            hook_dpps(e)
        c = case()
        res.append({"case": c, "out": run(e, c)})
    with open(path, "w") as fh:
        json.dump(res, fh, separators=(",", ":"))
    print("cases", len(res))


if __name__ == "__main__":
    main(sys.argv[1])

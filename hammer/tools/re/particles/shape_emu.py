"""Run particles 20261124's C_INIT_CreateWithinSphereTransform (0x18012ffe0, whole blocks 0x180131110) and
C_INIT_CreateWithinBox (0x180136e60) and C_INIT_InitialVelocityNoise (0x18013f030, 0x18013e1d0) through their own vf 0x120 in unicorn on init_emu.py's fake collection, with random
inputs, transforms of every type, bias and output fields. Writes the inputs and the result bits for
create-within.test.ts.

    python shape_emu.py <out.json> [cases]    (HAMMER_BINARIES = the folder holding particles / tier0 20261124)

- V_powf (IAT 0x180467868) runs natively: tier0 20261124 loaded with ctypes; the block path's rsqrtps / rcpps too;
- the thread's random stream (TLS +0x110) is filled as FUN_18000d4e0 does, afresh for each case;
- CreateWithinBox's vf 0x120 (0x1801368d0) only logs before 0x1800a0e60, which is called instead.
"""
import ctypes, json, math, os, struct, sys
from unicorn.x86_const import *
from init_emu import *
from init_emu import R, world, vec_input, float_input, i32, u64, byte
from emu_base import BIN

SPHERE, BOX, NOISE = 0x1804f6f70, 0x1804f9ef8, 0x1804eb1f8
_t0 = ctypes.WinDLL(os.path.join(BIN, "tier0_20261124.dll"))
_t0.V_powf.restype, _t0.V_powf.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
hook_import(0x180467868, lambda uc: set_xmm_f(0, _t0.V_powf(xmm_f(0), xmm_f(1))))
heap = [HEAP + 0x60_0000]


def calc_count(uc): uc.reg_write(UC_X86_REG_RAX, max(uc.reg_read(UC_X86_REG_R8) & 0xffffffff, 4))


def vec_alloc(uc):
    old, new, had = uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9)
    if old and had: uc.mem_write(heap[0], bytes(uc.mem_read(old, min(had, new))))
    uc.reg_write(UC_X86_REG_RAX, heap[0]); heap[0] += (new + 0x1f) & ~0xf


hook_import(0x180467920, calc_count); hook_import(0x180467930, vec_alloc)
MA = SCR + 0x300  # g_pMemAlloc: its frees do nothing
u64(0x180467980, MA); u64(MA, MA + 0x10); u64(MA + 0x10, MA + 0x20); u.mem_write(MA + 0x20, struct.pack("<Q", IMP) * 16)
native_sse(0x1801317f6, 0x52, 1, 0)
native_sse(0x18036bee0, 0x53, 0, 0)
RNG = TLS + 0x110


def seed_thread():
    x, t = 0x12345678, []
    for _ in range(55 * 4):
        t.append(F((x >> 16) * 1.5258789e-05)); x = ((x + 1) * 0xBB40E62D) & 0xffffffff
    put(RNG, t); u64(RNG + 0x370, RNG + 23 * 16); u64(RNG + 0x378, RNG + 54 * 16)


def bias_input(at):
    """Mostly plain scales, as the game's files have them."""
    k = R.random()
    if k > 0.7: return vec_input(at)
    v = vec_input(at, True); v["literal"] = [1.0, 1.0, 1.0] if k < 0.4 else [F(R.uniform(0, 2)) for _ in range(3)]
    put(at + 0x14, v["literal"])
    return v


def sphere(c, at, w):
    x = OBJ + 0xbc0
    k = dict(cls="CreateWithinSphereTransform", floats=[float_input(OBJ + o) for o in (0x1e8, 0x360, 0xc28, 0xda0)],
             bias=bias_input(OBJ + 0x4d8), lo=vec_input(OBJ + 0xf20, R.random() < 0.5), hi=vec_input(OBJ + 0x15f8, R.random() < 0.5),
             abs=[R.choice([0.0, 0.0, 1.0, -1.0]) for _ in range(3)] if R.random() < 0.5 else [0.0] * 3, exp=F(R.choice([1, 1, 2, 0.5, 0.75, 1.3, 3.25, -0.5, 0])),
             local=R.random() < 0.6, out=R.choice([0, 0, 0, 21]), vel=R.choice([2, 2, 2, 2, 21, 19]),
             xf=dict(type=R.choice([2, 2, 2, 2, 0, 3, 3]), turn=R.random() < 0.8, cp=R.randint(0, 3), max=R.randint(0, 3), grow=F(R.choice([0, 0, 2, 4]))))
    if k["out"] == 21 and k["vel"] == 21: k["vel"] = 2
    put(OBJ + 0xbb0, k["abs"]); put(OBJ + 0xf18, [k["exp"]]); byte(OBJ + 0xf1c, k["local"]); byte(OBJ + 0xf1d, any(k["abs"]))
    i32(OBJ + 0x1cd0, k["out"], k["vel"])
    f = k["xf"]; i32(x + 0x10, f["type"]); byte(x + 0x5a, f["turn"]); i32(x + 0x5c, f["cp"], f["max"]); put(x + 0x64, [f["grow"]])
    return k, SPHERE, (1 << k["out"]) | (1 << k["vel"]) | (4 if k["out"] == 0 else 0)


def box(c, at, w):
    k = dict(cls="CreateWithinBox", lo=vec_input(OBJ + 0x1e8), hi=vec_input(OBJ + 0x8c0), cp=R.randint(0, 3), local=R.random() < 0.5,
             evenly=R.random() < 0.4, seed=R.choice([-1, -1, 5, 700]))
    i32(OBJ + 0xf98, k["cp"]); byte(OBJ + 0xf9c, k["local"]); byte(OBJ + 0xfa0, k["evenly"]); i32(OBJ + 0xfa4, k["seed"])
    return k, BOX, 5


def noise(c, at, w):
    x, some = OBJ + 0x1af0, lambda: [R.choice([0.0, 0.0, 1.0]) for _ in range(3)] if R.random() < 0.5 else [0.0] * 3
    k = dict(cls="InitialVelocityNoise", lo=vec_input(OBJ + 0xa50), hi=vec_input(OBJ + 0x1128), offLoc=vec_input(OBJ + 0x200),
             floats=[float_input(OBJ + o) for o in (0x8d8, 0x1800, 0x1978)], abs=some(), inv=some(), noDt=R.random() < 0.3,
             xf=dict(type=R.choice([0, 0, 2, 2, 3]), turn=R.random() < 0.8, cp=R.randint(-1, 3), max=R.randint(0, 3), grow=F(R.choice([0, 2]))))
    put(OBJ + 0x1e8, k["abs"] + k["inv"]); byte(OBJ + 0x1b58, k["noDt"]); f = k["xf"]
    if f["type"] == 3: f["cp"] = max(0, f["cp"])
    i32(x + 0x10, f["type"]); byte(x + 0x5a, f["turn"]); i32(x + 0x5c, f["cp"], f["max"]); put(x + 0x64, [f["grow"]])
    return k, NOISE, 4


def shape(make):
    c, at, w = world(); B = c.BASE
    u.mem_write(OBJ, bytes(0x2000)); seed_thread()
    if R.random() < 0.15: w["dt"] = 0.0; put(B + 0x64, [0.0])
    heap[0] = HEAP + 0x60_0000; w["values"] = R.choice([0, 0, 2, 5, 15]); u64(B + 0x150, w["values"])
    k, vt, mask = make(c, at, w); u64(OBJ, vt)
    call(0x1800a0e60, OBJ, B, w["first"], w["n"], (mask, SEED))
    last = w["first"] + w["n"]
    # live_init_emu.py sends the vectors into field 3, all of which is recorded then: the blocks write over the first one
    outs = [0, 2, 21] + [3] * (3 in (k.get("out"), k.get("vel")))
    k.update(w, outs=outs, res=[c.read_attr(at[a], 1 if a == 3 else 3, last)[0 if a == 3 else w["first"]:] for a in outs],
             drawn=struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"])
    return k


if __name__ == "__main__":
    out = [shape(m) for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 40) for m in (sphere, sphere, box, noise)]
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":")); print(len(out), "cases")

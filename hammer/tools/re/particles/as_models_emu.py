"""C_OP_RenderAsModels (particles.dll: load 0x1802db6d0, new particles 0x1802db960, every step 0x1802db730) with scenesystem.dll's own
transforms (vf 0x338 0x1800d7a50) in unicorn: the model each new particle gets and its object's matrix, for
web/src/features/particle-render/as-models.test.ts.  python as_models_emu.py out.json rounds seed"""
from op2_emu import *
from op2_emu import R, F, U32
SS = 0x60_0000_0000 >> 4
_pe = pefile.PE(os.path.join(H.BIN, "scenesystem_20261124.dll"), fast_load=True); _img = bytes(_pe.get_memory_mapped_image())
u.mem_map(SS, (max(len(_img), _pe.OPTIONAL_HEADER.SizeOfImage) + 0xffff) & ~0xffff); u.mem_write(SS, _img); u.mem_write(SS + 0x4dc80, b"\xc3")  # the object's new bounds
X = HEAP + 0xc8_0000; MESHSYS, SCENESYS, ROOT, THINGS, OBJ24, LIST, MODELS = (X + 0x8000 * i for i in range(7))
made = []


def create(uc):
    m = (uc.reg_read(UC_X86_REG_RDX) - MODELS) // 16; o = THINGS + 0x100 * len(made); made.append(m); uc.reg_write(UC_X86_REG_RAX, o)


u64(0x180655be0, MESHSYS); u64(MESHSYS, MESHSYS + 8); hook_import(MESHSYS + 8 + 0x98, create)
u64(0x180655bf0, SCENESYS); u64(SCENESYS, SCENESYS + 8); u64(SCENESYS + 8 + 0x338, SS + 0xd7a50); hook_import(SCENESYS + 8 + 0x458, lambda uc: None)
AXES = [3, 7, 10, 16, 18]


def one():
    c, w = collection(); B, n = c.BASE, w["n"]; first = R.randint(0, n - 1); made.clear(); u.mem_write(THINGS, bytes(0x3000)); u.mem_write(OBJ24, bytes(0x800))
    given = dict(m_flModelScale=R.choice([1.0, 1.0, F(R.uniform(-2, 4))]), m_bNonUniformScaling=R.random() < 0.5, m_nXAxisScalingAttribute=R.choice(AXES), m_nYAxisScalingAttribute=R.choice(AXES), m_nZAxisScalingAttribute=R.choice(AXES))
    slots = ready("C_OP_RenderAsModels", OBJ, given, B); lst = [(R.random() < 0.85, R.choice([1.0, 1.0, 0.0, -1.0, F(R.uniform(0, 5))])) for _ in range(R.randint(0, 5))]
    for i, (there, weight) in enumerate(lst): u64(LIST + 16 * i, MODELS + 16 * i if there else 0); put(LIST + 16 * i + 8, [weight])
    i32(OBJ + 0x230, len(lst)); u64(OBJ + 0x238, LIST); call(0x1802db6d0, OBJ, DEF)
    u64(B + 0x1e0, ROOT); u64(ROOT + 0xb8, 1); u64(B + 0x398, OBJ24); flat = [a for a in (3, 12, 20) if R.random() < 0.35]
    for a in flat: byte(B + 0x460 + a, 0)
    call(0x1802db960, OBJ, B, first, n - first); drawn = struct.unpack("<i", u.mem_read(B + 0x910, 4))[0] - w["counter"]
    at = [(struct.unpack("<Q", u.mem_read(OBJ24 + 8 * p, 8))[0] - THINGS) // 0x100 if p >= first else -1 for p in range(n)]; chosen = [made[o] if 0 <= o < len(made) else -1 for o in at[first:]]
    for p in range(n): u64(OBJ24 + 8 * p, THINGS + 0x100 * p)
    call(0x1802db730, OBJ, B)
    return dict(n=n, first=0, start=first, time=w["time"], dt=w["dt"], prevDt=w["prevDt"], sysSeed=w["sysSeed"], counter=w["counter"], earlier=w["earlier"], cps=w["cps"], cur={a: w["cur"][a] for a in (0, 3, 4, 7, 10, 12, 16, 18, 20)}, f=given, list=lst, flat=flat, chosen=chosen, drawn=drawn, matrix=[list(get(THINGS + 0x100 * p + 0x30, 12)) for p in range(n)])


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3])); out = [one() for _ in range(int(a[2]))]
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases")

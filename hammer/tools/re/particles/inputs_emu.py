"""What a particle function tells about itself at load, by its class name: the fields its post-load (vf 0x30) changes, the order it
registers its inputs in (vf 0x50, into +0x1c8; the renderers with texture layers pick those first, vf 0x48), the seed slot each input
takes in that order (vf 0x18 of the input, as 0x1800ac850 calls it) and the control points it reports (vf 0x70), with random values in
every field. For web/src/features/particle-sim/function-inputs.test.ts.

    python inputs_emu.py <out.json> [rounds] [seed] [class,class..|all]   (the environment of op2_emu.py; class names in full)

A class without a vtable in the dll is an abstract base (nothing makes one): it is left out and named."""
import random, sys
import workshop_cases as K, op2_emu as X
from op2_emu import *

R = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
text = P.get_memory_mapped_image()
def input_table(cls):
    """The vtable of an input class, by its type descriptor."""
    td = text.find((".?AV" + cls + "@@").encode() + b"\0") - 16; at = -1
    while (at := text.find(struct.pack("<I", td), at + 1)) >= 0:
        col = at - 12
        if struct.unpack_from("<I", text, col)[0] == 1 and struct.unpack_from("<I", text, col + 20)[0] == col and struct.unpack_from("<I", text, col + 4)[0] == 0: return PB + text.find(struct.pack("<Q", PB + col)) + 8
    raise KeyError(cls)
TABLES = {}
XYZ, INTERP = ("m_FloatComponentX", "m_FloatComponentY", "m_FloatComponentZ"), "m_FloatInterp"
PARTS = (*XYZ, INTERP)
FLOATS = [-2.0, -1.0, 0.0, 0.25, 0.5, 1.0, 2.0, 1000.0]
cp = lambda: R.choice([-5, -1, 0, 1, 2, 5, 9, 40, 62, 63, 64, 70]); kind = lambda enum: R.choice(list(WEB["enums"][enum]["items"]))[0]
def an_input(ty):
    if ty.endswith("FloatInput"): return dict(m_nType=R.choice([kind("ParticleFloatType_t"), "PF_TYPE_RANDOM_UNIFORM", "PF_TYPE_RANDOM_BIASED"]), m_nMapType=R.choice([0, 0, 1]), m_nControlPoint=cp(), m_nRandomMode=R.randint(0, 1))
    if ty.endswith("VecInput"):
        t = R.choice([kind("ParticleVecType_t"), 11, 12]); n = ENUMS["ParticleVecType_t"].get(t, t)
        return dict(m_nType=t, m_nControlPoint=cp(), m_nDeltaControlPoint=cp(), **{k: an_input("CParticleFloatInput") for k in (XYZ if n == 11 else (INTERP,) if n in (12, 13, 14) else ())})
    if ty == "CParticleTransformInput": return dict(m_nType=kind("ParticleTransformType_t"), m_nControlPoint=R.randint(0, 9), m_nControlPointRangeMax=R.randint(0, 12), m_bUseOrientation=R.random() < 0.5)
    return dict(m_nType=kind("ParticleModelType_t"), m_nControlPoint=cp())


ELEMENT = re.compile(r"CUtl(?:Lean)?Vector<\s*(\w+)\s*>$")
def holds(ty):
    """The struct an array's entries are, when it has numbers or inputs."""
    m = ELEMENT.match(ty); return m[1] if m and m[1] in CLASSES else None
def a_value(n, ty, some):
    if ty.endswith("Input"): return an_input(ty)
    if ty == "bool": return None if n.startswith("m_bDisable") else R.random() < 0.5
    if ty == "int32": return R.randint(-1, 9) if "Num" in n else R.randint(-3, 4) if "Field" in n else cp()
    if ty == "ParticleAttributeIndex_t": return R.randint(-1, 34)
    if ty == "float32": return R.choice(FLOATS)
    if ty in WEB["enums"] and WEB["enums"][ty]["items"]: return kind(ty)
    if ty == "CStrongHandle<InfoForResourceTypeCTextureBase>": return R.choice(["a.vtex", "a.vtex", ""])
    if holds(ty): return [fields(holds(ty), some) for _ in range(R.randint(0, 7 if holds(ty) == "TextureGroup_t" else 2))]
    if ty in CLASSES and not ty.startswith("CColorGradient"): return fields(ty, some)
    return None
SKIP = {"m_nOpEndCapState", "m_nToolsVisibility", "m_bNormalizeToStopTime", "m_flOpStartFadeInTime", "m_flOpEndFadeInTime", "m_flOpStartFadeOutTime", "m_flOpEndFadeOutTime", "m_flOpFadeOscillatePeriod", "m_flOpTimeOffsetMin", "m_flOpTimeOffsetMax", "m_flOpTimeScaleMin", "m_flOpTimeScaleMax", "m_nOpTimeOffsetSeed", "m_nOpTimeScaleSeed", "m_nOpStrengthMinSeed", "m_nOpStrengthMaxScaleSeed", "m_nOpStrengthScaleSeed", "m_bReplaceTextureWithGradient"}
def fields(cls, some=1.0):
    """Random values; `some`: the part of the fields that gets one."""
    out = {}
    for n, (ty, _) in fields_of(cls).items():
        if n in SKIP or R.random() > (max(some, 0.7) if ty == "int32" else some): continue
        v = a_value(n, ty, some)
        if v is not None and v != {}: out[n] = v
    return out


MINE = K.MINE + 0x3000
LIST, ROWS, COUNTER, ME, SLOT0, DEFVT, ARRAYS, TEXTURE = MINE, HEAP + 0xb0_0000, MINE + 0x800, MINE + 0x810, 8, MINE + 0x900, HEAP + 0xc0_0000, MINE + 0xc00
MOST = 1000  # the definition's vf 0xc8 (its largest count)
def tables(ty, at):
    """The vtables a constructor sets, of an input and of a vector's parts."""
    if ty not in TABLES: TABLES[ty] = input_table(ty)
    u64(at, TABLES[ty])
    if ty.endswith("VecInput"):
        names = fields_of("CParticleVecInput")
        for k in PARTS: tables(names[k][0], at + names[k][1])


# an input of every sprite card renderer that is no schema field: made by the constructor (0x1802be422) as a literal 0, registered
# behind m_flAlphaReferenceSoftness (0x1802c54ea); C_OP_RenderSprites' post-load makes it a random one (0x180350979)
HIDDEN = {c: (0x2d38, "(+0x2d38)", "CParticleCollectionRendererFloatInput") for c in ("C_OP_RenderSprites", "C_OP_RenderTrails", "C_OP_RenderRopes")}
free = [0]
def place(cls, at, given, path=""):
    """What is embedded in an object: {address: (path, type)} of its inputs and of its numbers. set_fields writes the rest."""
    inputs, numbers = {}, {}
    for n, (ty, o) in fields_of(cls).items():
        a, p, v = at + o, path + n, given.get(n) if isinstance(given, dict) else None
        if ty.endswith("Input"): tables(ty, a); inputs[a] = (p, ty)
        elif ty in ("int32", "bool", "float32", "ParticleAttributeIndex_t") or ty in ENUMS: numbers[a] = (p, ty)
        elif holds(ty):
            size, base = CLASSES[holds(ty)]["size"], ARRAYS + free[0]; free[0] += size * len(v or []); u.mem_write(base, bytes(size * len(v or []) + 16)); i32(a, len(v or []), len(v or [])); u64(a + 8, base)
            for i, e in enumerate(v or []):
                defaults(holds(ty), base + i * size, e); x = place(holds(ty), base + i * size, e, f"{p}[{i}]."); inputs.update(x[0]); numbers.update(x[1])
        elif ty in CLASSES and ty != "ParticleAttributeIndex_t" and not ty.startswith("CColorGradient"): defaults(ty, a, v or {}, False); x = place(ty, a, v or {}, p + "."); inputs.update(x[0]); numbers.update(x[1])
        elif ty == "CStrongHandle<InfoForResourceTypeCTextureBase>" and path: u64(a, TEXTURE if v != "" else 0)  # its constructor (0x1803525e0) names one
    return inputs, numbers
def defaults(cls, at, given, whole=True):
    base = {"m_bEnabled": True} if cls == "TextureGroup_t" else WEB["classes"].get(cls, {}).get("defaults", {}) if whole else {}
    for n, (ty, o) in fields_of(cls).items():
        v = given.get(n, base.get(n))
        if v is None or holds(ty) or ty.startswith("CStrongHandle"): continue
        if isinstance(v, (int, float, str)) and not ty.startswith("CUtl") or isinstance(v, dict) and ty.endswith("Input"): X.write(ty, at + o, v)


def number(at, ty):
    b = bytes(u.mem_read(at, 4)); return bool(b[0]) if ty == "bool" else struct.unpack("<f", b)[0] if ty == "float32" else struct.unpack("<i", b)[0]
def one(cls):
    f = fields(cls, R.choice([0.25, 0.25, 1.0])); vt = X.vtable(cls); free[0] = 0
    if not vt: raise RuntimeError("abstract: no vtable")
    u.mem_write(OBJ, bytes(max(0x1000, CLASSES[cls]["size"]))); u64(OBJ, vt); set_fields(cls, OBJ, {k: v for k, v in f.items() if not isinstance(v, list)})
    inputs, numbers = place(cls, OBJ, f)
    if cls in HIDDEN: o, n, ty = HIDDEN[cls]; tables(ty, OBJ + o); inputs[OBJ + o] = (n, ty)
    version = R.choice([0, 1, 2, 3, 4, 8, 13]); keep = bytes(u.mem_read(DEF, 0x400)); u64(DEF, DEFVT); i32(DEF + 8, version); byte(DEF + 0x334, 0)
    try: return told(cls, f, inputs, numbers, version, struct.unpack("<40Q", u.mem_read(vt, 320)))
    finally: u.mem_write(DEF, keep)
def told(cls, f, inputs, numbers, version, slots):
    old = {a: number(a, t) for a, (_, t) in numbers.items()}
    if slots[6] != 0x180018100: call(slots[6], OBJ, DEF)
    loaded = {n: now for a, (n, t) in numbers.items() if (now := number(a, t)) != old[a]}
    if slots[9] != 0x180018100: call(slots[9], OBJ, DEF)
    u.mem_write(OBJ + 0x1c8, bytes(0x10)); u64(ME, OBJ); call(slots[10], OBJ, ME); n, at = struct.unpack("<i", u.mem_read(OBJ + 0x1c8, 4))[0], struct.unpack("<Q", u.mem_read(OBJ + 0x1d0, 8))[0]
    order = struct.unpack("<%dQ" % n, u.mem_read(at, 8 * n)); i32(COUNTER, SLOT0); taken = {}
    for i in order: call(struct.unpack("<Q", u.mem_read(struct.unpack("<Q", u.mem_read(i, 8))[0] + 0x18, 8))[0], i, COUNTER)
    slot = lambda at: (lambda v: v if v < 0 else (v - SLOT0) // 4)(struct.unpack("<i", u.mem_read(at + 0x88, 4))[0])
    vec = fields_of("CParticleVecInput")
    for i in order:
        name, ty = inputs[i]
        if ty.endswith("FloatInput"): taken[name] = slot(i)
        if ty.endswith("VecInput"):
            t = struct.unpack("<i", u.mem_read(i + 0x10, 4))[0]
            for k in XYZ if t == 11 else PARTS[3:] if t in (12, 13, 14) else (): taken[name + "." + k] = slot(i + vec[k][1])
    u.mem_write(LIST, bytes(0x420)); u64(LIST + 8, ROWS); i32(LIST + 0x10, 2000); call(slots[14], OBJ, version, LIST); m = struct.unpack("<i", u.mem_read(LIST, 4))[0]; rows = []
    for r in range(m):
        b = bytes(u.mem_read(ROWS + 0x40 * r, 0x40)); c, sl, us = struct.unpack_from("<i", b, 0)[0], *struct.unpack_from("<2i", b, 16); rows.append([c, struct.unpack_from("<i", b, 4)[0], sl, us, b[0x18], *struct.unpack_from("<3f", b, 0x1c)])
    return dict(cls=cls, version=version, f=f, loaded=loaded, order=[inputs[i][0] for i in order], seeds=(struct.unpack("<i", u.mem_read(COUNTER, 4))[0] - SLOT0) // 4, slots=taken, reports=rows, noted=u.mem_read(LIST + 0x418, 1)[0])


hook_import(DEFVT + 0xc8, lambda uc: uc.reg_write(UC_X86_REG_RAX, MOST))
hook_import(0x1804678a8, lambda uc: None)  # Warning
# the layers' list (+0x2ec0) grows through tier0's UtlVectorMemory; the renderer settings 0x18065bc18 point at are zeros
def grow(uc):
    at = ARRAYS + 0x4_0000 + free[0]; used = uc.reg_read(UC_X86_REG_R9) & 0xffffffff; free[0] += (uc.reg_read(UC_X86_REG_R8) + 15) & ~15; was = uc.reg_read(UC_X86_REG_RCX)
    if used and was: uc.mem_write(at, bytes(uc.mem_read(was, used)))
    uc.reg_write(UC_X86_REG_RAX, at)
hook_import(0x180467930, grow); hook_import(0x180467920, lambda uc: uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_R8) + 4)); u64(0x18065bc18, MINE + 0xd00)
if __name__ == "__main__":
    a = sys.argv; out, err = [], {}; names = a[4] if len(a) > 4 else "all"; bases = {b["name"] for c in CLASSES.values() for b in c["bases"]}
    for name in [c for c in CLASSES if c.startswith(("C_OP_", "C_INIT_"))] if names == "all" else names.split(","):
        for _ in range(int(a[2]) if len(a) > 2 else 3):
            try: out.append(one(name))
            except Exception as e: s = f"{name} {e!r}" + ("" if "abstract" in str(e) else f" rip {u.reg_read(UC_X86_REG_RIP):x}"); err[s] = err.get(s, 0) + 1
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases", err or "")

"""More fields for op2_emu.py: the pre-emission operators that make a snapshot of their own (generators.vectors.json). The snapshot
they hand to the particle manager (vf 0x150) and the point it goes on (0x180036710) are recorded; strings are Python's, with tier0's
own Slice and V_snprintf; the model is a list of triangles.

    python op2_emu.py <out.json> [rounds] [seed] "" generator_cases
"""
from rest_cases import *
from rest_cases import R, F, r3, unit
import rare_cases, math
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9

reg = W.reg; made = {}
SLOT = {i.name.decode(): i.address for e in W.P.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}
VEC_SLOTS = {0: 0, 1: 2, 2: 21, 3: 6, 6: 43, 7: 15}; ONE_SLOTS = {10: 3, 14: 18, 20: 9}


def fill(uc):
    n, at = struct.unpack("<i", struct.pack("<I", reg(uc, UC_X86_REG_R8) & 0xffffffff))[0], struct.unpack("<24Q", uc.mem_read(reg(uc, UC_X86_REG_R9), 192)); n = max(n, 0)
    if n: assert all(not p or i in VEC_SLOTS or i in ONE_SLOTS for i, p in enumerate(at)), at
    made.update(count=n, fields={a: list(struct.unpack(f"<{n * k}I", uc.mem_read(at[i], 4 * n * k))) for t, k in ((VEC_SLOTS, 3), (ONE_SLOTS, 1)) for i, a in t.items() if at[i]} if n else {})


SNAP = HEAP + 0xe5_0000
def new_snapshot(uc): u64(reg(uc, UC_X86_REG_RDX), SNAP); uc.reg_write(UC_X86_REG_RAX, reg(uc, UC_X86_REG_RDX))
hook_import(W.TYPES + 0x10 + 0x148, new_snapshot); hook_import(W.TYPES + 0x10 + 0x150, fill)
KEPT = []
def instead(at, fn):
    hook = lambda uc, a, s, d: fn(uc)
    u.mem_write(at, b"\xc3"); u.hook_add(UC_HOOK_CODE, hook, begin=at, end=at); KEPT.append(hook)
instead(0x180036710, lambda uc: made.update(cp=struct.unpack("<i", struct.pack("<I", reg(uc, UC_X86_REG_RDX) & 0xffffffff))[0]))

# ---- strings
text_at = lambda uc, p: bytes(uc.mem_read(p, 0x1000)).split(b"\0")[0] if p else b""
def keep(uc, at, s): p = H.heap[0]; H.heap[0] += (len(s) + 0x20) & ~0xf; uc.mem_write(p, s + b"\0"); u64(at, p)
of = lambda uc, at: text_at(uc, struct.unpack("<Q", uc.mem_read(at, 8))[0])
_slice = T0["?Slice@CUtlString@@QEBA?AV1@HH@Z"]; _slice.restype, _slice.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
_print = T0["V_snprintf"]; signed = lambda v: struct.unpack("<i", struct.pack("<I", v & 0xffffffff))[0]
def native_slice(s, a, b): own, out = ctypes.c_char_p(s), ctypes.c_void_p(0); _slice(ctypes.byref(own), ctypes.byref(out), a, b); return ctypes.string_at(out.value) if out.value else b""
def native_print(fmt, v, size=700): b = ctypes.create_string_buffer(size); _print(b, size, fmt, v); return b.value
def set_(uc): keep(uc, reg(uc, UC_X86_REG_RCX), text_at(uc, reg(uc, UC_X86_REG_RDX)))
def set_direct(uc): keep(uc, reg(uc, UC_X86_REG_RCX), bytes(uc.mem_read(reg(uc, UC_X86_REG_RDX), signed(reg(uc, UC_X86_REG_R8)))))
def append(uc): at = reg(uc, UC_X86_REG_RCX); keep(uc, at, of(uc, at) + text_at(uc, reg(uc, UC_X86_REG_RDX)))
def replace(uc): out = reg(uc, UC_X86_REG_RDX); keep(uc, out, of(uc, reg(uc, UC_X86_REG_RCX)).replace(text_at(uc, reg(uc, UC_X86_REG_R8)), text_at(uc, reg(uc, UC_X86_REG_R9)))); uc.reg_write(UC_X86_REG_RAX, out)
def slice_(uc): out = reg(uc, UC_X86_REG_RDX); keep(uc, out, native_slice(of(uc, reg(uc, UC_X86_REG_RCX)), signed(reg(uc, UC_X86_REG_R8)), signed(reg(uc, UC_X86_REG_R9)))); uc.reg_write(UC_X86_REG_RAX, out)
def format_(uc):
    fmt, v = text_at(uc, reg(uc, UC_X86_REG_RDX)), reg(uc, UC_X86_REG_R8); whole = fmt == b"%i"
    keep(uc, reg(uc, UC_X86_REG_RCX), native_print(fmt, ctypes.c_int(signed(v)) if whole else ctypes.c_double(struct.unpack("<d", struct.pack("<Q", v))[0])))
for name, fn in (("?Set@CUtlString@@QEAAXPEBD@Z", set_), ("?SetDirect@CUtlString@@QEAAXPEBDH@Z", set_direct), ("?Append@CUtlString@@QEAAXPEBD@Z", append), ("?Replace@CUtlString@@QEBA?AV1@PEBD0_N@Z", replace),
                 ("?Slice@CUtlString@@QEBA?AV1@HH@Z", slice_), ("?Format@CUtlString@@QEAAHPEBDZZ", format_), ("?FreeMemoryBlock@CUtlString@@AEAAXXZ", lambda uc: None),  ("?Purge@CUtlString@@QEAAXXZ", lambda uc: u64(reg(uc, UC_X86_REG_RCX), 0)),
                 ("??8CUtlString@@QEBA_NAEBV0@@Z", lambda uc: uc.reg_write(UC_X86_REG_RAX, int(of(uc, reg(uc, UC_X86_REG_RCX)) == of(uc, reg(uc, UC_X86_REG_RDX))))),
                 ("V_snprintf", lambda uc: uc.mem_write(reg(uc, UC_X86_REG_RCX), native_print(text_at(uc, reg(uc, UC_X86_REG_R8)), ctypes.c_int(signed(reg(uc, UC_X86_REG_R9))), reg(uc, UC_X86_REG_RDX)) + b"\0"))): hook_import(SLOT[name], fn)
_mod = T0["V_fmodd"]; _mod.restype, _mod.argtypes = ctypes.c_double, [ctypes.c_double] * 2
from emu_base import XMM
low = lambda i: struct.unpack("<d", u.reg_read(XMM[i]).to_bytes(16, "little")[:8])[0]
hook_import(SLOT["V_fmodd"], lambda uc: uc.reg_write(XMM[0], int.from_bytes(struct.pack("<d", _mod(low(0), low(1))), "little")))
libm(SLOT["V_fmodf"], "V_fmodf", 2)


def display(c, w):
    word = lambda: "".join(R.choice("0123456789ABCxyz .:*-+~}{!") for _ in range(R.choice([0, 1, 3, 3, 5, 9]))); typed = flag(0.6); own = R.choice(["", "", word()]); given = R.choice([word(), word(), "12:45", "3.5*"])
    n = R.choice([0, 1, 3, 3, 5, 8]); marks = [R.choice([-1, 0, 1, 2]) for _ in range(R.choice([0, 0, 1, 3, 6]))]; names = {v: k for k, v in ENUMS["ParticleMultiSegmentSpecialCharacter_t"].items()}
    prepend = flag(0.6) or not (own or given if typed else "1"); scroll = R.choice([0, 0, 0, 1, 2, -1, -5, 7.5, between(-30, 30)]); value = R.choice([lit(12), lit(-3), lit(0), lit(3.25), lit(1e12), once(-99, 999), lit(0.000004)])
    old = R.choice([dict(text="", value=HUGE, scroll=0x7fffffff)] * 2 + [dict(text=R.choice([own or given, "12"]), value=R.choice([12.0, 5.0]), scroll=R.choice([math.floor(scroll), 3]))]); made.clear()
    def before():
        keep(u, c.BASE + 0x938, own.encode()); keep(u, OBJ + 0x1f8, given.encode()); keep(u, SEED + 8, old["text"].encode()); put(SEED + 0x10, [old["value"]]); i32(SEED + 0x14, old["scroll"])
        i32(OBJ + 0x4f0, len(marks)); u64(OBJ + 0x4f8, LISTS)
        if marks: i32(LISTS, *marks)
    def after(): return dict(made=dict(made), left=dict(text=of(u, SEED + 8).decode("latin1"), value=floats_at(SEED + 0x10, 1)[0], scroll=struct.unpack("<i", u.mem_read(SEED + 0x14, 4))[0]))
    return dict(f=dict(m_nCPSnapshot=cp(), m_nSegCount=R.choice(list(ENUMS["ParticleMultiSegmentCountSelection_t"])), m_nInputType=typed and "PARTICLE_MULTISEGMENT_SELECTION_STRING" or "PARTICLE_MULTISEGMENT_SELECTION_FLOAT",
                       m_strDefaultString=given, m_flValue=value, m_flScollOffset=lit(scroll), m_SpecialCharList=[names[m] for m in marks], m_flMinCount=R.choice([lit(n), once(-1, 6)]), m_flMaxCount=R.choice([lit(3), lit(9), once(0, 9)]),
                       m_bPrependEmpty=prepend, m_flDigitsAfterDecimal=R.choice([lit(1), lit(0), lit(4), lit(-1)]), m_flRadius=once(0, 9), m_flSpacing=once(0, 3), m_vecColorLit=R.choice([dict(m_nType="PVEC_TYPE_LITERAL_COLOR", m_LiteralColor=[255, 90, 3, 255]), vonce(2)]),
                       m_vecColorUnlit=R.choice([dict(m_nType="PVEC_TYPE_LITERAL_COLOR", m_LiteralColor=[5, 5, 5, 255]), vonce(2)])), generator=dict(text=own, was=old), before=before, after=after)


MODEL = HEAP + 0xe6_0000; mesh = {}
def found(uc): at = reg(uc, UC_X86_REG_RCX); u64(at + 0x28, MODEL if mesh.get("on") else 0); uc.reg_write(UC_X86_REG_RAX, at)
instead(0x1800a1200, found); instead(0x18037d650, lambda uc: uc.reg_write(UC_X86_REG_RAX, len(mesh["parts"]))); instead(0x18037d230, lambda uc: uc.reg_write(UC_X86_REG_RAX, 0))
instead(0x18037d580, lambda uc: uc.reg_write(UC_X86_REG_RAX, MODEL + 0x100 + 0x300 * (reg(uc, UC_X86_REG_RDX) & 0xffffffff)))


def surface(c, w):
    """Draw calls of a few triangles, some of them flat ones, in one or two meshes."""
    made.clear(); on = flag(0.9); size = R.choice([0.05, 1, 2, 8]); parts = [[[[r3(20), [F(R.uniform(-size, size)), F(R.uniform(-size, size))]] for _ in range(R.randint(3, 6))] for _ in range(R.randint(0, 3))] for _ in range(R.randint(1, 2))]
    tris = [[[R.randrange(len(call_)) for _ in range(3 * R.randint(0, 5))] for call_ in part] for part in parts]; mesh.update(on=on, parts=parts); t = w["time"]; nxt = R.choice([2.0 ** -126, 2.0 ** -126, 2.0 ** -126, F(t - 0.5), F(t - 0.5), t, F(t + 1)])
    for part, ix in zip(parts, tris):
        for call_, i in zip(part, ix):
            for q in range(0, len(i), 3):
                if flag(0.8): i[q:q + 3] = R.sample(range(len(call_)), 3)
    def before():
        u.mem_write(MODEL, bytes(0x700)); u64(MODEL, MODEL + 0x80); i32(MODEL + 0x20, 1); put(SEED + 8, [nxt]); at = MODEL + 0x1000
        for m, (part, ix) in enumerate(zip(parts, tris)):
            r, a = MODEL + 0x100 + 0x300 * m, at; at += 0x400; i32(r + 0x200, len(part)); u64(r + 0x208, a)
            for call_, i in zip(part, ix):
                u.mem_write(a, bytes(0x70)); i32(a, len(i) // 3); u64(a + 8, at); u64(a + 0x18, at + 0x800); a += 0x70
                for k, (p, uv) in enumerate(call_): put(at + 0x48 * k, p); put(at + 0x48 * k + 0x28, uv)
                if i: i32(at + 0x800, *i)
                at += 0x1000
    pos, uv, all_ = [], [], []
    for part, ix in zip(parts, tris):
        for call_, i in zip(part, ix): all_ += [k + len(pos) for k in i]; pos += [v[0] for v in call_]; uv += [v[1] for v in call_]
    host["gravity"] = g = R.choice([[0.0, 0.0, -800.0], r3(900)]); gap = lambda: R.choice([lit(size / 2), lit(size / 3), lit(size), lit(between(size / 6, size)), lit(R.choice([0, -2, 0.02]) if size == 0.05 else size)])
    return dict(f=dict(m_nCPSnapshot=cp(), m_modelInput=dict(m_nType=3, m_nControlPoint=1), m_flRecalcRate=R.choice([lit(0), lit(-1), once(-1, 3)]), m_flUSpacing=gap(), m_flVSpacing=gap(), m_flSurfaceOffset=R.choice([lit(0), once(-9, 9)]),
                       m_bSetNormal=flag(0.6), m_bSetUp=flag(0.6), m_bSetGravity=flag(0.4), m_bSetUV=flag(0.6)), host=dict(gravity=g), generator=dict(mesh=dict(pos=sum(pos, []), uv=sum(uv, []), tris=all_) if on else None, was=dict(next=nxt)),
                before=before, after=lambda: dict(made=dict(made), left=dict(next=floats_at(SEED + 8, 1)[0])))


SCENE, LIGHT = HEAP + 0xe7_0000, HEAP + 0xe7_1000; u64(0x180655bf0, SCENE); u64(SCENE, SCENE + 0x10); gone = [0]
def make_light(uc): uc.mem_write(LIGHT, bytes(0x300)); uc.mem_write(LIGHT + 0xe0, bytes(uc.mem_read(reg(uc, UC_X86_REG_RDX), 0x120))); gone[0] = 0; uc.reg_write(UC_X86_REG_RAX, LIGHT)
for slot, fn in ((0x130, make_light), (0x310, lambda uc: uc.reg_write(UC_X86_REG_RAX, 1)), (0x318, lambda uc: None), (0xe0, lambda uc: None), (0x80, lambda uc: gone.__setitem__(0, 1))): hook_import(SCENE + 0x10 + slot, fn)


def light_source(c, w):
    n = w["n"]; box = [[between(-90, 0) for _ in range(3)], [between(0, 90) for _ in range(3)]]; varied = flag(); was = R.choice([None, dict(at=r3(50), color=[between(0, 900) for _ in range(3)], range=between(1, 90))])
    if flag(0.1): box[1][R.randrange(3)] = -90.0
    rewrite(c, w, 3, [between(0, R.choice([2, 30])) for _ in range(n)])
    def before():
        byte(c.BASE + 0x467, 4 if varied else 0); u64(c.BASE + 0x1e0, SCENE + 0x800); put(c.BASE + 0x210, box[0] + box[1]); u64(SEED, LIGHT if was else 0); u.mem_write(LIGHT, bytes(0x300)); gone[0] = 0
        if was: put(LIGHT + 0x178, was["at"]); put(LIGHT + 0xe4, was["color"]); put(LIGHT + 0xfc, [was["range"]])
    def after():
        on = struct.unpack("<Q", u.mem_read(SEED, 8))[0]; byte(c.BASE + 0x467, 4); assert bool(on) != bool(gone[0]) or not was
        return dict(light=[*floats_at(LIGHT + 0x178, 3), *floats_at(LIGHT + 0xe4, 3), floats_at(LIGHT + 0xfc, 1)[0]] if on else None)
    return dict(f=dict(m_vColorTint=R.choice([[255, 255, 255, 255], [R.randint(0, 255) for _ in range(4)]]), m_flBrightnessScale=R.choice([1.0, between(-1, 3), 0.001]), m_flRadiusScale=R.choice([4.0, between(-1, 9), 0.01]), m_flMinimumLightingRadius=R.choice([0.0, between(0, 50)]),
                       m_flMaximumLightingRadius=R.choice([100000.0, between(0, 90)]), m_flPositionDampingConstant=R.choice([0.1, 0.0, between(0, 2)])), box=box, state=dict(light=was), before=before, after=after, **(dict(alphas="own") if varied else {}))


# what the query answers in Hammer: no sound value, the time of day's default, water below 0 (0x1807f37c0)
hook_import(Q + 0x10 + 0x1a0, lambda uc: uc.reg_write(UC_X86_REG_RAX, SCENE + 0x900)); hook_import(Q + 0x10 + 0x1a8, lambda uc: set_xmm_f(0, 0.0))
hook_import(Q + 0x10 + 0x1b8, lambda uc: uc.mem_write(reg(uc, UC_X86_REG_RDX), bytes(uc.mem_read(reg(uc, UC_X86_REG_R9), 12))))
hook_import(Q + 0x10 + 0x1c8, lambda uc: (put(reg(uc, UC_X86_REG_R9), [0.0]), uc.reg_write(UC_X86_REG_RAX, int(floats(uc, reg(uc, UC_X86_REG_R8) + 8) < 0)))); hook_import(SLOT["GetCurrentThreadId"], lambda uc: uc.reg_write(UC_X86_REG_RAX, 1))
floats = lambda uc, at: struct.unpack("<f", uc.mem_read(at, 4))[0]; part = lambda: R.choice([0, 1, 2, 2, 3, -1])
def sound(c, w): return dict(f=dict(m_nOutputControlPoint=R.choice([1, 5]), m_nOutputField=part(), **span("m_flInputMin", "m_flInputMax", -2, 2), **span("m_flOutputMin", "m_flOutputMax", -50, 50)))
def daytime(c, w): return dict(f=dict(m_nControlPointNumber=R.choice([1, 5, 70]), m_vecDefaultValue=r3(90)))
def to_water(c, w): return dict(f=dict(m_nSourceCP=cp(), m_nDestCP=R.choice([1, 5]), m_nCPField=part()))


SPECS = {"DriveCPFromGlobalSoundFloat": sound, "SetControlPointPositionToTimeOfDayValue": daytime, "SetControlPointFieldToWater": to_water, "UpdateLightSource": light_source, "MultiSegmentDisplaySnapshotGenerator": display, "ModelSurfaceSnapshotGenerator": surface}

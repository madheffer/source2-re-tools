"""The particle snapshot extraction of modeldoc_editor.dll 20261124 (0x1808677f0 -> 0x1808668a0) in unicorn, on meshes made with
the dll's own calls (0x180548730, 0x18054b880, 0x180555310, 0x18054aa40, 0x18054eb90).

    python snapshot_extract_emu.py <out.json> [cases]     (web/src/features/modeldoc/mesh-source/md-vsnap-extract.vectors.json: 30)
Writes the cases with the dll's outputs, floats as float32 bits.
The memory allocator is a stand-in and the log calls are recorded; everything else is the dlls' own code."""
import json, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
# weld_emu.py's loader (two dlls, the allocator stand-in) on the ModelDoc editor
src = open(os.path.join(HERE, "weld_emu.py"), encoding="utf8").read().split("def run(case)")[0]
src = src.replace("hammer_20261112.dll", "modeldoc_editor_20261124.dll").replace("tier0_20261112.dll", "tier0_20261124.dll")
src = "\n".join(l for l in src.splitlines() if "0x181376330" not in l and "0x181376340" not in l)
exec(src)

sys.path.insert(0, os.path.join(HERE, "..", "rnquery"))
import capstone, rn_emu  # noqa: E402
T0 = T0_EXPORTS
_call = Emu.call
def _safe(self, *a, **k):
    try:
        return _call(self, *a, **k)
    except Exception as x:
        rip, sp = self.u.reg_read(UC_X86_REG_RIP), self.u.reg_read(UC_X86_REG_RSP)
        st = struct.unpack("<200Q", self.u.mem_read(sp, 1600))
        raise RuntimeError("%s at %x, stack %s" % (x, rip, [hex(v) for v in st if 0x180001000 <= v < 0x1810d0000 or T0_BASE <= v < T0_BASE + 0x400000][:8])) from None
Emu.call = _safe
f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
bits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
WIDTH = {1: 1, 2: 1, 3: 1, 7: 2, 10: 2, 0xb: 3, 0xc: 3, 0xd: 3, 0x10: 3, 0x11: 4}


class Snap(Emu):
    def __init__(self):
        super().__init__()
        self.logs = []
        self.u.hook_add(UC_HOOK_CODE, lambda uc, *_: self.ret(uc, 1), begin=T0["LoggingSystem_IsChannelEnabled"], end=T0["LoggingSystem_IsChannelEnabled"])
        self.u.hook_add(UC_HOOK_CODE, self.log, begin=T0["LoggingSystem_Log"], end=T0["LoggingSystem_Log"])
        self.u.hook_add(UC_HOOK_CODE, self.aligned_alloc, begin=T0["MemAlloc_AllocFunc"], end=T0["MemAlloc_AllocFunc"])
        self.u.hook_add(UC_HOOK_CODE, self.aligned_free, begin=T0["MemAlloc_FreeFunc"], end=T0["MemAlloc_FreeFunc"])
        # unicorn adds dpps's four products in a row, the hardware in pairs (rnquery/rn_emu.py); the transform functions use it
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        for a, end in ((0x180526cd0, 0x180526f30), (0x180526f40, 0x180527090), (0x180052f60, 0x180053000)):
            for i in md.disasm(bytes(self.u.mem_read(a, end - a)), a):
                if i.mnemonic == "dpps":
                    self.u.hook_add(UC_HOOK_CODE, lambda uc, at, size, i: rn_emu.Emu._dpps(self, uc, at, size, i), begin=i.address, end=i.address, user_data=i)
        tls = 0x7600_0000_0000
        self.u.mem_map(tls, 0x10000)
        self.u.mem_write(tls + 0x100, struct.pack("<Q", tls + 0x1000) * 0x100)
        self.u.mem_write(tls + 0x1218, struct.pack("<i", -0x80000000))
        self.u.mem_write(tls + 0x58, struct.pack("<Q", tls + 0x100))
        self.u.msr_write(0xC0000101, tls)
        for a, v in ((0x180bf5d90, -1), (0x180bf5d24, -0x80000000)):  # _Init_thread_header / _footer
            self.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, v: (uc.mem_write(uc.reg_read(UC_X86_REG_RCX), struct.pack("<i", v)), self.ret(uc, 0)), begin=a, end=a, user_data=v)
        for a in (0x180012430, 0x1800124c0, 0x180012550, 0x1800125e0):  # the invalid handles
            self.call(a)
        self.u.mem_write(0x1818d7fe0, struct.pack("<8f", 0, 0, 0, 1, 0, 0, 0, 1))  # the identity transform 0x18000dc80 makes
        self.u.hook_add(UC_HOOK_CODE, lambda uc, *_: self.ret(uc, 0), begin=0x180bf5cd0, end=0x180bf5cd0)  # atexit
        self.keep = (bytes(self.u.mem_read(0x1816d0000, 0x400000)), self.brk)

    def fresh(self):
        self.u.mem_write(0x1816d0000, self.keep[0]); self.brk = self.keep[1]; self.logs = []

    def cs(self, p):
        return bytes(self.u.mem_read(p, 256)).split(b"\0")[0].decode() if p else ""

    def q(self, p):
        return struct.unpack("<Q", self.u.mem_read(p, 8))[0]

    def i(self, p):
        return struct.unpack("<i", self.u.mem_read(p, 4))[0]

    def log(self, uc, *_):
        sp = uc.reg_read(UC_X86_REG_RSP)
        s, a = self.cs(uc.reg_read(UC_X86_REG_R8)), [uc.reg_read(UC_X86_REG_R9), self.q(sp + 0x28)]
        while "%s" in s:
            s = s.replace("%s", self.cs(a.pop(0)), 1)
        self.logs.append(s)
        self.ret(uc, 0)

    def text(self, s):
        return self.put(s.encode() + b"\0")

    def add(self, st, name, typ, rows):
        self.call(0x180555310, st, self.text(name), typ, 0, stack=(0,))
        k = self.i(st + 8) - 1
        o = self.q(self.q(st + 0x10) + 8 * k)
        assert self.i(o + 0x2c) == WIDTH[typ], (typ, self.i(o + 0x2c))
        fmt = "I" if typ in (1, 2) else "if" if typ == 7 else "%df" % WIDTH[typ]
        self.u.mem_write(self.q(o + 0x40), b"".join(struct.pack("<" + fmt, *[v & 0xffffffff if typ in (1, 2) else v for v in r]) for r in rows))

    def skeleton(self, bones):
        items = self.put(b"".join(struct.pack("<8fQiI", *b[2], *b[1], self.text(b[0]), -1, 0) for b in bones) or b"\0")
        return self.put(struct.pack("<iiQiiQQ", len(bones), 0, items, len(bones), 0, 0, 0))

    def streams(self, m):
        st, out = m + 0x38, []
        n = self.i(m)
        for k in range(self.i(st + 8)):
            o = self.q(self.q(st + 0x10) + 8 * k)
            self.call(0x180544ba0, st, k)
            name, typ, w = self.cs(self.u.reg_read(UC_X86_REG_RAX)), self.i(o + 0x28), self.i(o + 0x2c)
            d = struct.unpack("<%dI" % (n * w), self.u.mem_read(self.q(o + 0x40), 4 * n * w)) if n else ()
            out.append([name, typ, [list(d[i * w:i * w + w]) for i in range(n)]])
        return out


def run(e, c):
    e.fresh()
    m, out = e.put(b"\0" * 0x400), e.put(b"\0" * 0x400)
    e.call(0x180548730, m); e.call(0x180548730, out)
    hs = []
    for _ in range(c["n"]):
        h = e.put(b"\0" * 16); e.call(0x18054b880, m, h); hs.append(bytes(e.u.mem_read(h, 16)))
    for f in c["faces"]:
        e.call(0x18054aa40, m, e.put(b"\0" * 16), e.put(b"".join(hs[v] for v in f)), len(f), stack=(0, 0))
    for s in c["v"]: e.add(m + 0x38, *s)
    for s in c["c"]: e.add(m + 0xb0, *s)
    src, mod, o = e.skeleton([[b, [0, 0, 0, 1], [0, 0, 0, 1]] for b in c["bones"]]), e.skeleton(c["model"]), c["o"]
    opt = e.put(struct.pack("<QQQQQQ6B2xf2B2x", m, mod, src, e.text(""), e.text(o["weightedBone"]), e.text(o["localBone"]), o["normals"], o["colors"], o["sortColor"],
                            o["sortTexcoordU"], o["skinToBones"], 1, o["threshold"], o["multibone"], 0))
    res = e.put(b"\0" * 32)
    e.call(0x1808677f0, opt, out, res)
    ok = e.u.reg_read(UC_X86_REG_RAX) & 1
    r = {"ok": ok, "original": e.i(res), "error": e.cs(e.q(res + 8)), "logs": list(dict.fromkeys(e.logs))}
    if ok:
        r["streams"] = e.streams(out)
        r["bones"] = [e.cs(e.q(e.q(out + 0x200) + 8 * k)) for k in range(e.i(out + 0x1f8))]
    return r


R = random.Random(20261225)
fl = lambda s=100: f32(R.uniform(-s, s))
NAMES = ["velocity", "scratch_vec", "lifespanPP", "lifespan", "spriteScalePP", "radius", "opacityPP", "spriteTwistPP", "rotation", "spriteTwistRatePP", "alpha2", "pitch", "Yaw",
         "glow_alpha", "scratch_float", "creation_time", "force_scale", "manual_animation_frame", "shader_extra_data_1", "shader_extra_data_2", "spriteNumPP", "sequence_number1", "particle_id",
         "color", "normal", "foo", "position"]


def row(t, nb):
    if t in (1, 2): return [R.choice([0, 0xffffffff, R.getrandbits(32)])] if t == 2 else [R.randint(-9, 9)]
    if t == 7: return [R.randint(-1, nb), f32(R.choice([0, .25, .5, .75, 1, R.random()]))]
    if t == 0xd and R.random() < .6:
        a = R.choice([-1., 1.]); return R.choice([[a, 0., 0.], [0., a, 0.], [0., 0., a]])
    return [R.choice([0., 1., 2.]) if R.random() < .3 else fl() for _ in range(WIDTH[t])]


def case(k):
    n, nb = R.randint(1, 9), R.randint(1, 5)
    faces = [R.sample(range(n), R.randint(3, min(n, 5))) for _ in range(R.randint(0, 5))] if n >= 3 else []
    nc = sum(map(len, faces))
    B = ["root", "Arm", "leg", "Zed", "hand"]
    def add(l, name, t, rows): 
        if all(x[0].lower() != name.lower() for x in l): l.append([name, t, [row(t, nb) for _ in range(rows)]])
    v, c = [["position$0", 0xc, [[fl(), fl(), fl()] for _ in range(n)]]] if k % 23 else [], []
    for l, m in ((v, n), (c, nc)):
        for _ in range(R.randint(0, 7)):
            nm = R.choice(NAMES)
            add(l, nm, 0x10 if nm == "velocity" and R.random() < .5 else R.choice([3, 3, 3, 3, 1, 0xb, 10, 0x11] if nm not in ("velocity", "scratch_vec") else [0xb, 0xb, 3]), m)
        if R.random() < .6: add(l, "normal$0", 0xd, m)
        if R.random() < .6: add(l, "color$0", 2, m)
        if R.random() < .5: add(l, "texcoord$0", 10, m)
        for j in range(R.choice([0, 0, 1, 2, 4, 6])): add(l, "w$%d" % j, 7, m)
    b = lambda p=.5: R.random() < p
    model = []
    for i in range(R.randint(0, 5)):
        q = [R.gauss(0, 1) for _ in range(4)]; s = sum(x * x for x in q) ** .5
        model.append([B[i].upper() if b(.3) else B[i], [fl(), fl(), fl(), f32(R.choice([1, 1, 2, .7]))], [f32(x / s) for x in q]])
    return {"n": n, "faces": faces, "v": v, "c": c, "bones": B[:nb], "model": model,
            "o": {"weightedBone": R.choice(["", "", "", "arm", "root", "none"]), "localBone": R.choice(["", "", "leg", "root", "ARM", "none"]), "normals": b(), "colors": b(), "sortColor": b(), "sortTexcoordU": b(.4),
                  "skinToBones": b(.4), "threshold": f32(R.choice([.75, .5, .25, 0])), "multibone": b()}}


if __name__ == "__main__":
    e, out = Snap(), []
    for k in range(int(sys.argv[2]) if len(sys.argv) > 2 else 400):
        c = case(k); c["r"] = run(e, c); out.append(c)
    with open(sys.argv[1], "w", newline="\n") as fh:
        fh.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "\n]\n")
    print(len(out), "cases,", sum(c["r"]["ok"] for c in out), "succeeded")

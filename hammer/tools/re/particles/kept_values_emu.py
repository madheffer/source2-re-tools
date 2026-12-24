"""Run particles 20261124's frame 0x1800474a0 (its clocks and the values it keeps with m_flMinimumTimeStep; no functions, no
children) and the sprite fill 0x1800238b0 (its values between two steps) in unicorn. The cases of kept-values.test.ts.

    python kept_values_emu.py <out.json> [cases] [seed]      (HAMMER_BINARIES = the folder holding particles 20261124)

- replaced: the first frame's pass 0x1800443f0 (its clocks only), the control points' save 0x180043ed0, the emission 0x180044630,
  the bounds 0x18004a190 / 0x18004a500, 0x180051230; the allocator behind g_pMemAlloc.
- between two frames the case changes some values and the count, as operators would.
"""
from init_emu import *

MALLOC, OBJV, RECS, PTRS, ARG = SCR + 0xc00, SCR + 0xc80, HEAP + 0x90_0000, HEAP + 0xa0_0000, SCR + 0xd00
RET = [0x180051230, 0x180043ed0, 0x180044630, 0x18004a190, 0x18004a500, 0x1800443f0]
for a in RET: u.mem_write(a, b"\xc3")
B, POOLSIZE = Collection.BASE, 0x4000


def first(uc, a, s, d):
    put(B + 0x64, [0.0]); put(B + 0x54, [F(1e23)]); i32(B + 0x8bc, struct.unpack("<i", u.mem_read(B + 0x8bc, 4))[0] & ~1)


u.hook_add(UC_HOOK_CODE, first, begin=0x1800443f0, end=0x1800443f0)
slot = 0x180047c17 + 7 + 0x41fd62  # g_pMemAlloc's import
u64(slot, MALLOC); u64(MALLOC, OBJV); u64(OBJV, OBJV + 0x10)
u64(0x18065aac8, SCR + 0xe00); u.mem_write(SCR + 0xe00, bytes(0x100))  # the least step's convar: 0 (0x180002bb0)
def alloc(uc): u.mem_write(HEAP + 0xc0_0000, b"\x7f" * POOLSIZE); uc.reg_write(UC_X86_REG_RAX, HEAP + 0xc0_0000)
hook_import(OBJV + 0x10 + 0x20, alloc)
hook_import(OBJV + 0x10 + 0x30, lambda uc: None)

ATTRS = {0: 3, 3: 1, 4: 1, 6: 3, 7: 1, 8: 1, 9: 1, 11: 1, 12: 1, 13: 1, 16: 1, 20: 1, 39: 1, 40: 1}
rnd = lambda a: [F(R.uniform(-50, 50)) for _ in range(3)] if a == 0 else [F(R.random()) for _ in range(3)] if a == 6 else F(R.random()) if a in (7, 16) else F(R.uniform(0, 9))
bits = lambda a: struct.unpack("<I", u.mem_read(a, 4))[0]


def one():
    u.mem_write(B, bytes(0xb00)); c = Collection(); top, least, d0 = F(R.choice([0.1, 0.1, 0.05, 0.02])), F(R.choice([0.1, 0.1, 0.066, 0.15, 0.001, 0.0])), F(R.choice([1 / 60, 0.01, 1 / 30, 0.1]))
    maxsim = R.random() < 0.15; k = dict(max=top, least=least, frames=[])
    if maxsim: k["sim"] = [F(R.uniform(0.02, 0.3)), F(R.uniform(0.01, 0.05)), R.randint(0, 5)]
    if R.random() < 0.15: k["stop"] = F(R.uniform(0.1, 0.5))
    u.mem_write(DEF, bytes(0x400)); u64(DEFP, DEF); u64(B + 0x18, DEFP); put(DEF + 0x31c, [k.get("stop", F(1e9))]); put(DEF + 0x320, [top])
    put(DEF + 0x32c, [least]); i32(B + 0x8bc, 1)
    if maxsim: put(DEF + 0x324, k["sim"][:2]); i32(DEF + 0x330, k["sim"][2])
    cap = R.choice([8, 12, 16]); n = 0; cur = {a: [rnd(a) for _ in range(cap)] for a in ATTRS}; k["cap"] = cap
    for a, r in ATTRS.items(): c.attr(a, r, cur[a]); byte(B + 0x840 + a, 1)
    u.mem_write(B + 0x840, bytes(u.mem_read(B + 0x460, 0x31)))
    u64(B + 0x288, c.ATTRS); i32(B + 0x27c, POOLSIZE); k["cur"] = cur
    for _ in range(14):
        dt = F(d0 * R.choice([1, 1, 1, R.uniform(0.3, 2.5)])); fr = dict(dt=dt); was = c.BASE and bits(B + 0x50)
        call_frame(dt); t, prev, clock = (bits(B + o) for o in (0x50, 0x54, 0x58)); kept = u.mem_read(B + 0x2a0, 8) != bytes(8)
        fr.update(time=t, prev=prev, clock=clock, step=bits(B + 0x64), kept=bool(kept))
        if t != was:  # as a step would leave it: some more particles, made in this step, and some values changed
            n1 = min(cap, n + R.choice([0, 1, 2])); now = struct.unpack("<f", struct.pack("<I", t))[0]; before = struct.unpack("<f", struct.pack("<I", prev))[0]
            ch = {a: {p: rnd(a) for p in range(n1) if p >= n or R.random() < 0.5} for a in ATTRS if a != 8}
            ch[8] = {p: R.choice([now, F((now + before) / 2)]) if before < 1e20 else now for p in range(n, n1)}
            for a, v in ch.items():
                at = struct.unpack("<Q", u.mem_read(B + 0x2d8 + 8 * a, 8))[0]; r = ATTRS[a]
                for p, x in v.items():
                    for j, y in enumerate(x if r > 1 else [x]): put(at + (p // 4) * 16 * r + 16 * j + 4 * (p % 4), [y])
            n = n1; fr["set"] = {str(a): [[p, x] for p, x in v.items()] for a, v in ch.items() if v}; fr["count"] = n; i32(B + 0x74, n, (n + 3) // 4)
        if n: fr["drawn"] = drawn(n)
        k["frames"].append(fr)
    return k


def call_frame(dt): set_xmm_f(1, dt); call(0x1800474a0, B)


def drawn(n):
    """0x1800238b0's records, by particle: x, y, z, the alpha's and the colours' bytes, radius, age, roll."""
    t, prev, clock = (struct.unpack("<f", u.mem_read(B + o, 4))[0] for o in (0x50, 0x54, 0x58))
    ahead = clock < t and prev <= clock and u.mem_read(B + 0x2a0, 8) != bytes(8) and not u.mem_read(B + 0x8c1, 1)[0] & 0x10
    u.mem_write(ARG, bytes(0x80)); u64(ARG, B); u64(ARG + 0x20, ARG + 0x60); put(ARG + 0x60, [1.0, 1.0, 0.0]); put(ARG + 0x28, [F(F(clock - prev) / F(t - prev)) if ahead else 0.0]); i32(ARG + 0x30, 16)
    u.mem_write(RECS, bytes(0x2000)); u.mem_write(PTRS, bytes(0x400)); call(0x1800238b0, 1, RECS, PTRS, 0, (0, ARG))
    ptr = sorted(struct.unpack("<%dQ" % n, u.mem_read(PTRS, 8 * n))); get1 = lambda p, row: bits(p + 16 * row)
    return [[get1(p, 1), get1(p, 2), get1(p, 3), get1(p, 4) & 0xff, *(get1(p, r) & 0xff for r in (5, 6, 7)), get1(p, 8), get1(p, 9), get1(p, 11)] for p in ptr]


if __name__ == "__main__":
    R.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 20261223); out = [one() for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 12)]
    json.dump(out, open(sys.argv[1], "w"), separators=(",", ":")); fr = [f for k in out for f in k["frames"]]
    print(len(out), "cases", len(fr), "frames", sum(f["kept"] for f in fr), "kept", sum(len(f.get("drawn", [])) for f in fr), "drawn")

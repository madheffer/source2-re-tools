"""FUN_1800c1c10 (CParticleVecInput random draw, particles_20261124.dll) in unicorn, checked against the formula
vec-input-random.ts ports: lane l, row k: T[(seed + counter + 4k + l) & 0xfff] * range_k + base_k, counter += 12.
Arguments as 0x1800bf42f passes them: xmm0..2 the base rows (+0xb0..), xmm3..5 the range rows (+0xe0..), rcx the
collection. Prints the number of cases that match bit for bit."""
import random, struct
from emu_base import u, call, put, F, XMM, Collection, set_xmm_f, xmm_f, PB, img

T = struct.unpack("<4096f", img[0x180598f60 - PB:0x180598f60 - PB + 4 * 4096])
c = Collection()
u.mem_write(0x1805ea4c0, struct.pack("<4i", 0, 1, 2, 3))  # 0x180008fd0 copies 0x180534540 here at start-up
rng = random.Random(7)
ok = n = 0
for case in range(300):
    seed, ctr = rng.randrange(0, 1 << 20), rng.randrange(0, 1 << 16)
    u.mem_write(c.BASE + 0x910, struct.pack("<ii", ctr, seed))
    base = [F(rng.uniform(-500, 500)) for _ in range(3)]
    rngv = [F(rng.uniform(-500, 500)) for _ in range(3)]
    for k in range(3):
        set_xmm_f(k, *[base[k]] * 4)
        set_xmm_f(3 + k, *[rngv[k]] * 4)
    call(0x1800c1c10, rcx=c.BASE)
    got = [[xmm_f(k, l) for l in range(4)] for k in range(3)]
    after = struct.unpack("<i", u.mem_read(c.BASE + 0x910, 4))[0]
    want = [[F(F(T[(seed + ctr + 4 * k + l) & 0xfff] * rngv[k]) + base[k]) for l in range(4)] for k in range(3)]
    n += 1
    if got == want and after == ctr + 12: ok += 1
    elif n - ok < 3: print("mismatch", case, got, want, after, ctr)
print(ok, "/", n)

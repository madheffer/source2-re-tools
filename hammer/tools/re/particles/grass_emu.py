"""C_OP_RenderFlattenGrass's draw 0x1802fdab0, a few in a row, for web/src/features/particle-render/flatten-grass.test.ts.
python grass_emu.py out.json rounds seed"""
from op2_emu import *
from op2_emu import R, F
X = HEAP + 0xc8_0000; CTX, ROOT, QUERY = X, X + 0x1000, X + 0x2000
asked = [0]


@lambda f: hook_import(QUERY + 8 + 0x1d0, f)
def query(uc): asked[0] += 1


def one():
    c, w = collection(); B, n = c.BASE, w["n"]; given = dict(m_flFlattenStrength=F(R.uniform(0, 9)), m_nStrengthFieldOverride=R.choice([19, 3, 7]), m_flRadiusScale=F(R.uniform(0, 4)))
    ready("C_OP_RenderFlattenGrass", OBJ, given, B); far = R.choice([1, 6, 20, 300])
    for a, v in ((2, lambda p, k: F(w["cur"][0][p][k] + R.uniform(-far, far))), (18, lambda p, k: F(R.choice([0.0, R.uniform(0, 300), R.uniform(-90, 90)])))):
        w["cur"][a] = [[v(p, k) for k in range(3)] if a == 2 else v(p, 0) for p in range(n)]
        for p in range(n):
            for k, x in enumerate(w["cur"][a][p] if a == 2 else [w["cur"][a][p]]): put(AREA + a * STEP + ((p // 4) * 4 * (3 if a == 2 else 1) + k * 4 + p % 4) * 4, [x])
    u.mem_write(CTX, bytes(0x100)); u64(QUERY, QUERY + 8); u64(B + 0x1d8, QUERY); i32(B + 0x8bc, 0); u64(B + 0x1e0, ROOT); u64(ROOT + 0xb8, 1); sums = []
    for _ in range(3): call(0x1802fdab0, OBJ, B, CTX); sums.append([x[0] for x in read_bank(18, n)])
    return dict({q: w[q] for q in ("time", "dt", "prevDt", "sysSeed", "counter", "earlier", "n")}, first=0, cps=[], cur={a: w["cur"][a] for a in (0, 2, 18)}, sums=sums)


if __name__ == "__main__":
    a = sys.argv; H.R.seed(int(a[3])); out = [one() for _ in range(int(a[2]))]
    json.dump(out, open(a[1], "w"), separators=(",", ":")); print(len(out), "cases,", asked[0], "times the query")

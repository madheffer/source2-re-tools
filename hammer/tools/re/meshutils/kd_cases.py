"""Cases for kd_emu.py: random clouds, grids with duplicates, a line, NaN-free ties; each with box queries."""
import json, random, struct
random.seed(77)
f = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
cases = []
def add(v, nq, r):
    q = []
    n = len(v) // 3
    for _ in range(nq):
        i = random.randrange(n)
        c = v[i * 3:i * 3 + 3]
        h = [random.choice([0.0, 0.03125, r * random.random()]) for _ in range(3)]
        q.append([f(c[k] - h[k]) for k in range(3)] + [f(c[k] + h[k]) for k in range(3)])
    q.append([-1e9] * 3 + [1e9] * 3)
    cases.append({"v": [f(x) for x in v], "q": q})
for n in (1, 5, 8, 9, 17, 40, 300, 2000):
    add([random.uniform(-100, 100) for _ in range(3 * n)], 30, 20)
for n in (9, 64, 500):
    add([float(random.randint(-3, 3)) * 8 for _ in range(3 * n)], 30, 10)
add([x for i in range(100) for x in (i * 0.5, 0.0, 0.0)], 30, 5)
add([x for i in range(200) for x in (random.choice([0.0, 0.01, 0.02, 1.0]), 5.0, random.choice([2.0, 2.03]))], 30, 1)
json.dump(cases, open("kd_cases.json", "w"))

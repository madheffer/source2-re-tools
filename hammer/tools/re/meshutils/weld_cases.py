"""Cases for weld_emu.py: float soups (one triangle per three vertices) of grids and spheres, jittered below and
above 1/32, with collapsed and repeated triangles."""
import json, math, random, struct
random.seed(4242)
f = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
def soup_of(v, t, jit):
    sv, st = [], []
    for k in range(0, len(t), 3):
        for i in t[k:k + 3]:
            st.append(len(sv) // 3)
            sv += [f(v[i * 3 + c] + random.uniform(-jit, jit)) for c in range(3)]
    return sv, st
def grid(nx, ny, h):
    v, t = [], []
    for j in range(ny):
        for i in range(nx):
            v += [i * 16.0, j * 16.0, h(i, j)]
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i; b = a + 1; c = a + nx; d = c + 1
            t += [a, b, d, a, d, c]
    return v, t
def sphere(nu, nv, r):
    v, t = [0, 0, r], []
    for j in range(1, nv):
        th = math.pi * j / nv
        for i in range(nu):
            ph = 2 * math.pi * i / nu
            v += [r * math.sin(th) * math.cos(ph), r * math.sin(th) * math.sin(ph), r * math.cos(th)]
    v += [0, 0, -r]
    last = len(v) // 3 - 1
    for i in range(nu):
        t += [0, 1 + i, 1 + (i + 1) % nu]
    for j in range(nv - 2):
        for i in range(nu):
            a = 1 + j * nu + i; b = 1 + j * nu + (i + 1) % nu
            t += [a, a + nu, b + nu - (nu if (i + 1) % nu == 0 and False else 0), a, b + nu, b] if False else [a, a + nu, b, b, a + nu, b + nu]
    for i in range(nu):
        a = 1 + (nv - 2) * nu + i; b = 1 + (nv - 2) * nu + (i + 1) % nu
        t += [a, last, b]
    return v, t
cases = []
for jit in (0.0, 0.01, 0.02, 0.03, 0.05):
    v, t = grid(6, 5, lambda i, j: math.sin(i) * 3)
    sv, st = soup_of(v, t, jit)
    cases.append({"v": sv, "t": st, "e": random.choice([0.0, 0.5, 4.0, 50.0])})
for jit in (0.0, 0.015):
    v, t = sphere(10, 6, 64.0)
    sv, st = soup_of(v, t, jit)
    cases.append({"v": sv, "t": st, "e": random.choice([1.0, 20.0])})
# tiny triangles that weld to a point or an edge, plus a repeated triangle
v, t = grid(4, 4, lambda i, j: 0.0)
sv, st = soup_of(v, t, 0.0)
n = len(sv) // 3
sv += [f(1.0), f(1.0), 0.0, f(1.01), f(1.0), 0.0, f(1.0), f(1.02), 0.0, 0.0, 0.0, 0.0, f(8.0), 0.0, 0.0, f(16.01), 0.0, 0.0]
st += [n, n + 1, n + 2, n + 3, n + 4, n + 5] + st[0:3]
cases.append({"v": sv, "t": st, "e": 2.0})
# a chain of points 0.02 apart: clusters go by representative, not transitively
sv = []
for i in range(30):
    sv += [f(i * 0.02), 0.0, 0.0, f(i * 0.02), 10.0, 0.0, f(i * 0.02 + 5), 0.0, 3.0]
cases.append({"v": sv, "t": list(range(len(sv) // 3)), "e": 1.0})
json.dump(cases, open("weld_cases.json", "w"))

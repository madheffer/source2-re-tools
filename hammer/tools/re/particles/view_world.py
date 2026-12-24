"""The camera of the query's scene (vf 0x2e0) for the emulated functions that look through it, and its up (vf 0x90)."""
import math
from hitbox_world import *
from hitbox_world import R, F, r3

DEFS, VIEW = HEAP + 0xef_0000, [None]
uni = lambda a, b: F(R.uniform(a, b))


def view_answer(uc):
    v = VIEW[0]; at = uc.reg_read(UC_X86_REG_R8)
    if v:
        put(at, [*v["origin"], *v["angles"], v["fov"], v["aspect"]]); put(at + 0x288, v["toScreen"])
        for b in (0, 1):
            for i in range(4):
                n = v["planes"][4 * b + i]; to = at + 0x30 + 0xa0 * b
                for a in range(4): put(to + 16 * a + 4 * i, [n[a]])
                for a in range(3): put(to + 0x70 + 16 * a + 4 * i, [abs(n[a])])
    ret(uc, int(v is not None))


def install(Q):
    u.mem_write(0x18036ed90, b"\xc3")  # the empty view's ctor, all of whose fields read here the answer writes
    u64(DEFS, DEFS + 0x10); u64(DEFS + 0x10, DEFS + 0x100); hook_import(DEFS + 0x150, lambda uc: ret(uc, 0))  # the definition's vf 0x50, whose answer is not used
    hook_import(Q + 0x10 + 0x2e0, view_answer); hook_import(Q + 0x10 + 0x90, lambda uc: (put(uc.reg_read(UC_X86_REG_RDX), [0.0, 0.0, 1.0]), ret(uc, uc.reg_read(UC_X86_REG_RDX))))


def camera():
    """A camera with the planes and the matrix a CFrustum has, near enough: screen-view.ts makes them bit for bit."""
    o = r3(300); ang = [uni(-89, 89) if R.random() < 0.6 else R.choice([0.0, 90.0, -90.0, 75.0, -80.0]), uni(-180, 180), 0.0 if R.random() < 0.7 else R.choice([90.0, uni(-180, 180)])]; fov = uni(20, 110); asp = uni(0.4, 2.5); near, far = 1.0, R.choice([300.0, 9000.0])
    (sp, cp), (sy, cy), (sr, cr) = ((math.sin(math.radians(x)), math.cos(math.radians(x))) for x in ang)
    fw = [cp * cy, cp * sy, -sp]; left = [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, sr * cp]; up = [cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp]
    row = lambda v: [*v, -sum(a * b for a, b in zip(v, o))]; t = 1 / math.tan(math.radians(fov / 2)); d = row(fw)
    x = [-t * a for a in row(left)]; y = [t * asp * a for a in row(up)]; z = [far / (far - near) * a for a in d]; z[3] -= near * far / (far - near); planes = []
    for s, r in ((-1, x), (1, x), (-1, y), (1, y), (1, z), (-1, z)):
        p = [a + s * b for a, b in zip(d, r)]; l = math.sqrt(sum(a * a for a in p[:3])); n = [a / l for a in p[:3]]; planes.append([F(a) for a in n] + [F(-p[3] / l - sum(a * b for a, b in zip(n, o)))])
    return dict(origin=o, angles=ang, fov=fov, aspect=asp, planes=planes + [[0.0] * 4] * 2, toScreen=[F(a) for a in x + y + z + d])

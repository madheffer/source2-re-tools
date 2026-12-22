"""build_emu.py -- RayTracingEnvironment's build and trace in hammer.dll 20261112 under unicorn, for the bit-exact
vectors of web/src/features/smart-props/rt-env.test.ts (docs/re/SMART_PROPS_HAMMER.md §6.2).

    python build_emu.py <out.json> [cases]

Each case makes environments with the real code: ctor 0x1803574e0, triangles by 0x1813972b0 (id, a, b, c, colour,
flags, hit object), instances by 0x181396d50 (env, 3x4), some holding instances of others (a model env over its mesh
envs), each provider env built (0x18139aa50, or 0x1813982d0 for one of instances), then SetupAccelerationStructure 0x1813982d0 on the world env (W+0x2bd0) and a few traces through
CMapDocSmartPropEvaluationEvironment vf0 0x1809e5d20 (as trace_emu.py). Out: per env its kd nodes, leaf refs, records,
box, instance order and world boxes and instance BVH; per trace the hit.
Imports run as Python stubs: g_pMemAlloc (vf1 alloc, vf2 realloc, vf3 free), UtlVectorMemory_*, the thread pool's
job call (vf 0xa8 runs the std::function inline: impl at +0x38, its vf2), ThreadMultiWait (signalled), the rest
return 0. The left-child jobs of RefineNode then run before the right child, as the port does.
"""
import json
import math
import os
import random
import struct
import sys

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, \
    UC_X86_REG_RAX, UC_X86_REG_RIP

sys.path.insert(0, os.path.dirname(__file__))
from trace_emu import Emu, TRAP, f32, rand_rot  # noqa: E402

FMAX = 3.4028234663852886e38


class BuildEmu(Emu):
    def __init__(self):
        super().__init__()
        u = self.u
        self.sizes = {}
        self.extra = []  # (name) for traps past the imports
        u.hook_add(UC_HOOK_CODE, self.on_trap, begin=TRAP, end=TRAP + 0x10000 - 1)
        import pefile
        from trace_emu import BIN
        pe = pefile.PE(os.path.join(BIN, "hammer_20261112.dll"), fast_load=True)
        pe.parse_data_directories()
        self.var = {}
        for d in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in d.imports:
                nm = imp.name.decode() if imp.name else ""
                if nm in ("g_pMemAlloc", "g_pThreadPool"):
                    self.var[nm] = imp.address
        self.brk = 0x1_0000_0000 + 0x10
        # the objects behind the data imports, made outside the per-case heap
        base = 0x2_0000_0000
        self.u.mem_map(base, 0x10000)
        mem_vt, pool_vt = base + 0x100, base + 0x1000
        for k in range(64):
            u.mem_write(mem_vt + 8 * k, struct.pack("<Q", self.trap("mem%d" % k)))
        for k in range(64):
            u.mem_write(pool_vt + 8 * k, struct.pack("<Q", self.trap("pool%x" % (8 * k))))
        stub = base + 0x2000  # pool vf 0xa8: rcx = function impl (+0x38), jmp [vtable + 0x10]
        u.mem_write(stub, bytes.fromhex("488b4a38488b01ff6010"))
        u.mem_write(pool_vt + 0xa8, struct.pack("<Q", stub))
        u.mem_write(base + 0x10, struct.pack("<Q", mem_vt))  # the IMemAlloc object
        u.mem_write(base + 0x20, struct.pack("<Q", pool_vt))  # the IThreadPool object
        u.mem_write(base + 0x30, struct.pack("<Q", base + 0x10))  # g_pMemAlloc
        u.mem_write(base + 0x38, struct.pack("<Q", base + 0x20))  # g_pThreadPool
        u.mem_write(self.var["g_pMemAlloc"], struct.pack("<Q", base + 0x30))
        u.mem_write(self.var["g_pThreadPool"], struct.pack("<Q", base + 0x38))

    def trap(self, name):
        a = TRAP + (len(self.traps) + len(self.extra)) * 4
        self.extra.append(name)
        return a

    def name_at(self, a):
        i = (a - TRAP) // 4
        return self.traps[i] if i < len(self.traps) else self.extra[i - len(self.traps)]

    def heap(self, n):
        p = (self.brk + 15) & ~15
        self.brk = p + max(n, 16)
        self.u.mem_write(p, b"\0" * max(n, 16))
        self.sizes[p] = n
        return p

    def on_trap(self, u, addr, size, _):
        nm = self.name_at(addr)
        a = [u.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)]
        sp = u.reg_read(UC_X86_REG_RSP)
        stack = lambda k: struct.unpack("<Q", bytes(u.mem_read(sp + 0x28 + 8 * k, 8)))[0]
        r = 0
        short = nm.split("!")[-1]
        if nm == "mem1":
            r = self.heap(a[1])
        elif nm == "mem2":
            r = self.heap(a[2])
            if a[1]:
                u.mem_write(r, bytes(u.mem_read(a[1], min(self.sizes.get(a[1], 0), a[2]))))
        elif nm == "mem17":  # GetSize
            r = self.sizes.get(a[1], 0)
        elif nm.startswith("mem") or nm.startswith("pool"):
            r = 1 if nm == "pool38" else 0
        elif "UtlVectorMemory_Alloc" in short:
            r = self.heap(a[2])
            if a[0] and a[3]:
                u.mem_write(r, bytes(u.mem_read(a[0], min(a[3], a[2]))))
        elif "CalcNewAllocationCount" in short:
            r = max(a[2], a[0] * 2, 4)
        elif "GetCurrentThreadId" in short:
            r = 1
        elif "ThreadMultiWait" == short or short.startswith("ThreadMultiWait@") or "ThreadMultiWait" in short and "Object" not in short and "Event" not in short:
            r = 1
        elif "Plat_FatalError" in short or "FailedAllocation" in short:
            msg = bytes(u.mem_read(a[0], 120)).split(b"\0")[0]
            arg = bytes(u.mem_read(a[1], 120)).split(b"\0")[0] if a[1] > 0x10000 else a[1]
            raise RuntimeError("fatal: %s %r %r at %x" % (nm, msg, arg, struct.unpack("<Q", bytes(u.mem_read(sp, 8)))[0]))
        u.reg_write(UC_X86_REG_RAX, r)
        ret = struct.unpack("<Q", bytes(u.mem_read(sp, 8)))[0]
        u.reg_write(UC_X86_REG_RSP, sp + 8)
        u.reg_write(UC_X86_REG_RIP, ret)

    def call_args(self, fn, args):
        u = self.u
        sp = 0x7000_0000 + 0x40_0000 - 0x2008  # rsp = 16n + 8 at entry
        from trace_emu import DONE
        u.mem_write(sp, struct.pack("<Q", DONE))
        for k, v in enumerate(args[4:]):
            u.mem_write(sp + 0x28 + 8 * k, struct.pack("<Q", v & 0xffffffffffffffff))
        u.reg_write(UC_X86_REG_RSP, sp)
        for reg, v in zip((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), args[:4]):
            u.reg_write(reg, v)
        u.emu_start(fn, DONE, count=200_000_000)
        if u.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError("stopped at %x" % u.reg_read(UC_X86_REG_RIP))
        return u.reg_read(UC_X86_REG_RAX)

    def q(self, p):
        return struct.unpack("<Q", bytes(self.u.mem_read(p, 8)))[0]

    def i32(self, p):
        return struct.unpack("<i", bytes(self.u.mem_read(p, 4)))[0]

    def new_env(self, flags):
        env = self.heap(0x200)
        self.call_args(0x1803574e0, [env])
        self.u.mem_write(env, struct.pack("<I", flags))
        return env

    def add_tri(self, env, tid, p, flags, obj):
        pa = [self.heap(12) for _ in range(3)]
        for k in range(3):
            self.u.mem_write(pa[k], struct.pack("<3f", *p[k]))
        col = self.heap(16)
        self.call_args(0x1813972b0, [env, tid, pa[0], pa[1], pa[2], col, flags & 0xffff, obj])

    def add_inst(self, env, sub, M):
        mp = self.heap(0x30)
        self.u.mem_write(mp, struct.pack("<12f", *M))
        self.call_args(0x181396d50, [env, sub, mp, 0])

    def dump(self, env):
        u = self.u
        nn, nodes = self.i32(env + 0x60), self.q(env + 0x68)
        kd = [list(struct.unpack("<II", bytes(u.mem_read(nodes + 8 * i, 8)))) for i in range(nn)]
        nr, refs = self.i32(env + 0xa0), self.q(env + 0xa8)
        rl = list(struct.unpack("<%di" % nr, bytes(u.mem_read(refs, 4 * nr)))) if nr else []
        nt = self.i32(env + 0x7c)
        shift, mask = self.i32(env + 0x80), self.i32(env + 0x84) & 0xffffffff
        table = self.q(env + 0x90)
        recs = []
        for i in range(nt):
            chunk = self.q(table + 8 + 16 * (i >> shift))
            recs.append(list(struct.unpack("<12I", bytes(u.mem_read(chunk + (i & mask) * 0x30, 0x30)))))
        box = list(struct.unpack("<6I", bytes(u.mem_read(env + 4, 24))))
        ni, il = self.i32(env + 0x170), self.q(env + 0x178)
        insts = []
        for i in range(ni):
            ip = self.q(il + 8 * i)
            insts.append({"env": self.q(ip), "wbox": list(struct.unpack("<6I", bytes(u.mem_read(ip + 0x70, 24))))})
        nb, bn = self.i32(env + 0x158), self.q(env + 0x160)
        ib = []
        for i in range(nb):
            b = bytes(u.mem_read(bn + 0x30 * i, 0x30))
            ib.append(list(struct.unpack("<3I4x3I4xiiB", b[:0x29])))
        return {"kd": [[w, s] for w, s in kd], "refs": rl, "recs": recs, "box": box, "insts": insts, "ib": ib}


def rand_tris(rng, n, center, spread):
    tris = []
    for k in range(n):
        c = [center[j] + rng.uniform(-spread, spread) for j in range(3)]
        r = rng.random()
        if r < 0.06:  # degenerate: a point or collinear corners
            a = [f32(c[j]) for j in range(3)]
            b = [f32(c[j] + (rng.uniform(-9, 9) if r < 0.03 else 0)) for j in range(3)]
            p = [a, b, [f32(a[j] + 2 * (b[j] - a[j])) for j in range(3)]]
        elif r < 0.14 and tris:  # an exact duplicate (equal-distance hits)
            p = [list(v) for v in rng.choice(tris)["p"]]
        elif r < 0.2:  # axis-aligned (lo == hi on an axis)
            ax = rng.randrange(3)
            p = [[f32(c[j] + (0 if j == ax else rng.uniform(-30, 30))) for j in range(3)] for _ in range(3)]
        else:
            p = [[f32(c[j] + rng.uniform(-30, 30)) for j in range(3)] for _ in range(3)]
        tris.append({"p": p, "flags": rng.choice([0, 0, 0, 0, 2, 0x20, 0x100, 2 | 0x20])})
    return tris


def rand_m(rng, ident=False):
    if ident or rng.random() < 0.3:
        R, s = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [1, 1, 1]
    else:
        R = rand_rot(rng)
        s = [rng.uniform(0.5, 2)] * 3 if rng.random() < 0.5 else [rng.uniform(0.5, 2) for _ in range(3)]
    t = [0, 0, 0] if ident else [rng.choice([0, 0, rng.uniform(-150, 150)]) for _ in range(3)]
    return [f32(R[r][c] * s[c]) if c < 3 else f32(t[r]) for r in range(3) for c in range(4)]


def make_case(rng):
    envs = [{"flags": 0, "tris": [], "insts": []}]  # 0: the world
    leaves = []
    for _ in range(rng.randint(1, 4)):
        n = rng.choice([rng.randint(1, 10), rng.randint(11, 40), rng.randint(33, 120)])
        envs.append({"flags": rng.choice([0, 0, 0x4000, 0x20, 0x10000, 0x90000]), "tris": rand_tris(rng, n, [0, 0, 0], 60), "insts": []})
        leaves.append(len(envs) - 1)
    if rng.random() < 0.5:  # a model env over some leaves by the identity
        envs.append({"flags": rng.choice([0x80b4000, 0x80b0000]), "tris": [], "insts": [{"env": e, "M": rand_m(rng, True)} for e in rng.sample(leaves, rng.randint(1, len(leaves)))]})
        leaves.append(len(envs) - 1)
    for _ in range(rng.randint(1, 6)):
        e = rng.choice(leaves)
        M = rand_m(rng)
        envs[0]["insts"].append({"env": e, "M": M})
        if rng.random() < 0.2:
            envs[0]["insts"].append({"env": e, "M": M})  # placed twice the same
    return {"envs": envs, "rays": []}


def world_tri(c, rng):
    # a random triangle's centroid through the placements down to it
    envs = c["envs"]
    e, M = 0, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
    for _ in range(4):
        if not envs[e]["insts"]:
            break
        it = rng.choice(envs[e]["insts"])
        A = it["M"]
        M = [sum(M[r * 4 + k] * A[k * 4 + cc] for k in range(3)) + (M[r * 4 + 3] if cc == 3 else 0) for r in range(3) for cc in range(4)]
        e = it["env"]
        if envs[e]["tris"]:
            break
    if not envs[e]["tris"]:
        return [0, 0, 0]
    tr = rng.choice(envs[e]["tris"])
    cl = [sum(v[j] for v in tr["p"]) / 3 for j in range(3)]
    return [M[r * 4] * cl[0] + M[r * 4 + 1] * cl[1] + M[r * 4 + 2] * cl[2] + M[r * 4 + 3] for r in range(3)]


def run_case(e, c, rng):
    e.reset_heap()
    e.brk = 0x1_0000_0010
    W = e.heap(0x2e20)
    ptr = {}
    world = W + 0x2bd0
    e.call_args(0x1803574e0, [world])
    ptr[0] = world
    order = sorted(range(1, len(c["envs"])), key=lambda i: bool(c["envs"][i]["insts"]))  # leaves first
    for i in order:
        d = c["envs"][i]
        env = e.new_env(d["flags"])
        for k, t in enumerate(d["tris"]):
            e.add_tri(env, k, t["p"], t["flags"], 0x1000 * i + k)
        for it in d["insts"]:
            e.add_inst(env, ptr[it["env"]], it["M"])
        # a provider builds its triangles' env itself (meshes 0x180d3c455, cables 0x180a11884: 0x18139aa50; the ctor
        # leaves an env built, and 0x1813972b0 does not clear it); an env of instances by 0x1813982d0 (0x18144683a)
        e.call_args(0x1813982d0 if d["insts"] else 0x18139aa50, [env])
        ptr[i] = env
    for it in c["envs"][0]["insts"]:
        e.add_inst(world, ptr[it["env"]], it["M"])
    e.call_args(0x1813982d0, [world])
    back = {v: k for k, v in ptr.items()}
    dumps = {}
    for i, p in ptr.items():
        d = e.dump(p)
        for it in d["insts"]:
            it["env"] = back[it["env"]]
        dumps[i] = d
    rays = []
    for _ in range(4):
        cw = world_tri(c, rng)
        start = [f32(cw[j] + rng.uniform(-150, 150)) for j in range(3)]
        dvec = [cw[j] - start[j] + rng.choice([0, rng.uniform(-3, 3)]) for j in range(3)]
        dist = math.sqrt(sum(x * x for x in dvec)) or 1
        ray = {"start": start, "dir": [f32(x) for x in dvec], "length": f32(rng.choice([dist * 1.5, 400.0, 32768.0])), "flags": rng.choice([0, 0, rng.randrange(128)])}
        sp_env = e.heap(16)
        e.u.mem_write(sp_env, struct.pack("<QQ", 0, W))
        rp = e.heap(0x20)
        e.u.mem_write(rp, struct.pack("<3f3ffI", *ray["start"], *ray["dir"], ray["length"], ray["flags"]))
        out = e.heap(0x20)
        hit = e.call_args(0x1809e5d20, [sp_env, rp, out]) & 0xff
        ray["out"] = {"hit": hit, "pos": e.bits(out, 3), "normal": e.bits(out + 12, 3), "obj": e.q(out + 0x18)}
        rays.append(ray)
    c["rays"] = rays
    c["dumps"] = {str(k): v for k, v in dumps.items()}


def main():
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    rng = random.Random(20261222)
    e = BuildEmu()
    cases = []
    for k in range(n):
        c = make_case(rng)
        run_case(e, c, rng)
        cases.append(c)
    json.dump(cases, open(sys.argv[1], "w"))
    hits = sum(r["out"]["hit"] for c in cases for r in c["rays"])
    print("cases", n, "rays", 4 * n, "hits", hits)


if __name__ == "__main__":
    main()

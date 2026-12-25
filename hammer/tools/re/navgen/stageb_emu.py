"""Run navsystem.dll 20261124's polygon stages B (NAV_TOOL.md §8 WP5) in unicorn, for the port's test vectors.

    python stageb_emu.py <cases.json> <out.json>
case: {"fn": ..., "pos": [x,y,z,...] doubles, "recs": [{dir, isDefault}] (optional), "polys": [{count, verts, normal,
       b40, i44, b62, i64, conn?, box?}], "args": [...]}
  connections : 0x18006ea50(proc, polys, params, distA, distB, zMult, angle, ignoreZ, overlap, allowMultiple)
out: {"pos", "recs", "polys" (with box and conn), "hits"}

The thread pool: processor +0x00 and tier0 g_pThreadPool are one fake pool. Its AddJob (vf 0x80) does nothing; its
wait (vf 0x68, called with a one-job array) jumps into the job's Execute 0x18006d230, which runs the job's functor on
this thread. The stage's own chunk 0 runs inline first, as in the dll; each chunk writes only its own list.
"""
import json, struct, sys
from nav_emu import (NavEmu, pack_poly_conn, unpack_poly_conn, pack_positions, unpack_positions, pack_records,
                     unpack_records)
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP

JOB_EXECUTE = 0x18006d230  # CFunctorJob vf 0x28: calls the functor at +0x88


class StageEmu(NavEmu):
    def __init__(self):
        super().__init__()
        t0exp = {e.name: 0x2_0000_0000 + e.address for e in self.t0.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
        vt = self.malloc(0x200)
        for k in range(0x40):
            fn = {16: self.free, 13: self.run_job}.get(k, None)
            self.u.mem_write(vt + k * 8, struct.pack("<Q", self.stub(fn or self.unhandled("pool vf %#x" % (k * 8)))))
        self.pool = self.malloc(0x40)
        self.u.mem_write(self.pool, struct.pack("<Q", vt))
        gpool = self.put(struct.pack("<Q", self.pool))
        for e in self.nav.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                if i.name == b"g_pThreadPool":
                    self.u.mem_write(i.address, struct.pack("<Q", gpool))
                elif i.name in (b"_V_strncpy",):
                    self.u.mem_write(i.address, struct.pack("<Q", t0exp[i.name]))

    def run_job(self, uc):
        job = struct.unpack("<Q", bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 8)))[0]
        uc.reg_write(UC_X86_REG_RCX, job)
        uc.reg_write(UC_X86_REG_RIP, JOB_EXECUTE)  # returns to the caller of vf 0x68 through the same return address


def setup(e, case):
    inp_obj = e.put(b"\0" * 0x200)
    proc = e.put(b"\0" * 0x100)
    e.u.mem_write(proc, struct.pack("<QQ", e.pool, inp_obj))
    vd = proc + 0x18
    e.utlvec_at(vd, pack_positions(case["pos"]), 0x18)
    e.utlvec_at(vd + 0x18, pack_records(case.get("recs", [])), 0x10)
    polys = e.utlvec([pack_poly_conn(e, p) for p in case["polys"]], 0x88)
    return proc, vd, polys


# branch counters (coverage of the cases)
MARKS = {
    0x18006aea6: "pairEnd",  # 0x18006a6c0 returns
    0x18006a776: "pairScored",  # past the 2D overlap test
    0x18006ac11: "multiA",  # two connections, adjacent on poly A
    0x18006ad4f: "multiB",  # adjacent on poly B
    0x18006ade4: "single",  # one connection
    0x180036b57: "segParallel",  # 0x1800369e0 parallel case
    0x180075e88: "bottleneckSplit",  # 0x180075cc0 calls 0x1800507e0
    0x180051c01: "dirCutEdge",  # 0x180051990 cuts an edge (0x180051cb0)
    0x180051ca1: "dirCorners",  # 0x180051990 splits at two corners (0x1800521d0)
    0x18005bc80: "boundaryCut",  # 0x18005b840 calls 0x1800507b0
    0x1800525d0: "edgePointSplit",
    0x18006cb10: "compact",  # 0x180075900 marks and compacts
    0x180050240: "dropEntry",  # 0x18006cb10 removes an entry to a dropped poly (swap-remove)  # 0x1800525d0 entered
}


def run(case):
    e = StageEmu()
    from unicorn import UC_HOOK_CODE
    hits = {v: 0 for v in MARKS.values()}
    for a, name in MARKS.items():
        e.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, n: hits.__setitem__(n, hits[n] + 1), user_data=name,
                     begin=a, end=a)
    proc, vd, polys = setup(e, case)
    a = case["args"]
    fn = case["fn"]
    if fn == "connections":
        e.call(0x18006ea50, proc, polys, 0, ("d", a[0]), ("d", a[1]), ("d", a[2]), ("d", a[3]), a[4] & 0xff,
               ("d", a[5]), a[6] & 0xff)
    else:
        raise ValueError(fn)
    then = case.get("then")
    if then == "bottleneck":  # 0x180075cc0(proc, polys, maxWidth)
        e.call(0x180075cc0, proc, polys, ("d", a[7]))
    elif then in ("multi", "boundary"):  # 0x18005be20(out, in, vd, tol) / 0x18005b840(out, in, vd)
        out = e.utlvec([], 0x88)
        if then == "multi":
            e.call(0x18005be20, out, polys, vd, ("d", a[7]))
        else:
            try:
                e.call(0x18005b840, out, polys, vd, timeout_us=20_000_000)
            except TimeoutError:
                return {"hang": True, "hits": hits}
        polys = out
    elif then == "small":  # 0x180075900(proc, out, in, params): params +0x2c area limit (f32), +0x58 skip byte
        out = e.utlvec([], 0x88)
        params = e.put(b"\0" * 0x2c + struct.pack("<f", a[7]) + b"\0" * 0x28 + bytes([a[8] & 0xff]) + b"\0" * 0x27)
        e.call(0x180075900, proc, out, polys, params)
        polys = out
    elif then is not None:
        raise ValueError(then)
    return {
        "pos": unpack_positions(e.read_utlvec(vd, 0x18)),
        "recs": unpack_records(e.read_utlvec(vd + 0x18, 0x10)),
        "polys": [unpack_poly_conn(e, b) for b in e.read_utlvec(polys, 0x88)],
        "hits": hits,
    }


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    out = []
    for k, c in enumerate(cases):
        out.append(run(c))
        print(k, "hang" if out[-1].get("hang") else "ok", flush=True)
    json.dump(out, open(sys.argv[2], "w"))
    for c, r in zip(cases, out):
        if not r.get("hang"): print(c["fn"], len(c["polys"]), "->", len(r["polys"]),
              "conns", sum(len(p["conn"]["entries"]) if p["conn"] else 0 for p in r["polys"]), r["hits"])

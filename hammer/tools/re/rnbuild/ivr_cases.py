"""vphysics2.dll 20261124 hull simplifier method 1 ("Incremental Vertex Reduction", 0x1803a3280(params, hull)) run in
unicorn on validated quickhulls of plane_cases' clouds (spheres, cylinders over 70 sides, random clouds); each result
dumped (qh_cases.dump) or null. Expected values for web/src/lib/rnbuild/ivr-simplify.test.ts.

    python ivr_cases.py <out.json>
"""
import json, random, sys
from rb_emu import RbEmu
from qh_cases import dump
from plane_cases import cases, hull, pack, params_for

METHOD1 = 0x1803a3280


def run():
    e = RbEmu()
    res = []
    R = random.Random(9)
    for k, (name, pts) in enumerate(cases()):
        prm = params_for(R, k)
        e.reset()
        b = hull(e, pts)
        if b is None:
            continue
        r = e.call(METHOD1, e.put(pack(prm)), b)
        d = {"method1": dump(e, r) if r else None}
        res.append({"name": name, "points": pts, "params": prm, "out": d})
        print(name, len(pts) // 3, prm, "->", d["method1"] and (len(d["method1"]["vertices"]), len(d["method1"]["faces"])),
              file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

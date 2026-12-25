"""vphysics2.dll 20261124 hull simplifier method 2 ("Incremental Face Reduction", 0x1803b39f0(params, hull)) run in
unicorn on validated quickhulls of plane_cases' clouds (spheres, cylinders over 70 sides, random clouds); each result
dumped (qh_cases.dump) or null. Expected values for web/src/lib/rnbuild/ifr-simplify.test.ts.

    python ifr_cases.py <out.json>
"""
import json, random, sys
from rb_emu import RbEmu
from qh_cases import dump
from plane_cases import cases, hull, pack, params_for

METHOD2 = 0x1803b39f0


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
        r = e.call(METHOD2, e.put(pack(prm)), b)
        d = {"method2": dump(e, r) if r else None}
        res.append({"name": name, "points": pts, "params": prm, "out": d})
        print(name, len(pts) // 3, prm, "->", d["method2"] and (len(d["method2"]["vertices"]), len(d["method2"]["faces"])),
              file=sys.stderr)
    return res


if __name__ == "__main__":
    json.dump(run(), open(sys.argv[1], "w"))

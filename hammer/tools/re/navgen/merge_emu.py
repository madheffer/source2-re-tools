"""Run navsystem.dll 20261124's MergePolys stage body 0x180073ba0 (and its parts) in unicorn.

    python merge_emu.py <cases.json> <out.json>
case: {"fn": "stage" | "vertex" | "split", "pos": [x,y,z,...] doubles, "polys": [{count, verts, normal, b40, i44, b62}],
       "args": [...]}
  stage  : 0x180073ba0(proc, out, in, angle, planar, seStart, seEnd, weldStart, weldEnd, numSteps); input +0x128 = 0
  vertex : 0x18005ca90(out, in, vd, angle, se, flag) on 0x168-byte polys
  split  : 0x1800584f0(out, in, maxVerts, tol, vd) on 0x168-byte polys
  join   : 0x180072b50(proc, polys) on 0x88-byte polys with their +0x80 connection lists; case "markups" = input +0x90
           volumes, "recs" = the vertex records (optional)
  corners / cornerEdge / twoEdges : 0x1800521d0(polys, vd, pi, i, j, list) / 0x180051cb0(polys, vd, pi, i, j, t,
           list) / 0x1800507e0(polys, vd, pi, i, t1, j, t2, list) on 0x88-byte polys with connection lists; "args" =
           [pi, i, j] / [pi, i, j, t] / [pi, i, t1, j, t2]; "list" = the index list's start (count, ints in place; null = none)
out: {"pos": [...], "polys": [...], "inp": [...] (the input vector after the call, for vertex)}; the splits add
"recs", "ret" (rax) and "list"
"""
import json, struct, sys
from nav_emu import (NavEmu, pack_poly, unpack_poly, pack_positions, unpack_positions, pack_poly_conn,
                     unpack_poly_conn, pack_records, unpack_records, pack_markup)


def run(case):
    e = NavEmu()
    # branch counters (coverage of the cases)
    marks = {
        0x18005db0b: "vertexJoin",  # 0x18005ca90: three polys replaced
        0x18005cf89: "keepPair",  # farther point at index 2
        0x18005cf5d: "swapPair",
        0x18005d148: "collinearCut",
        0x18005e890: "newVertex",  # 0x18005e510 adds the cut vertex
        0x18005e4d7: "pickSwap",  # 0x18005dfa0 swaps the pair
        0x180058d62: "triangulate",  # 0x1800584f0 fallback
        0x18005778d: "bridgeQuad",  # 0x1800574d0 makes a quad (0x18004bbe0)
        0x180072e35: "edgeCut",  # 0x180072b50: an open edge on a markup face (0x1800722b0)
        0x180072746: "cutSplit",  # 0x1800722b0 splits the best poly (0x1800510e0)
        0x180072a44: "cutConnect",  # 0x1800722b0 connects the piece edge
    }
    hits = {v: 0 for v in marks.values()}
    from unicorn import UC_HOOK_CODE
    for a, name in marks.items():
        e.u.hook_add(UC_HOOK_CODE, lambda uc, addr, size, n: hits.__setitem__(n, hits[n] + 1), user_data=name,
                     begin=a, end=a)
    fn = case["fn"]
    if fn == "join":
        return run_join(e, case, hits)
    if fn in ("corners", "cornerEdge", "twoEdges"):
        return run_psplit(e, case, hits)
    big = fn != "stage"
    size = 0x168 if big else 0x88
    # processor: +0x08 input (byte +0x128 = 0), +0x18 vertex data (positions vector, records vector at +0x18)
    inp_obj = e.put(b"\0" * 0x200)
    proc = e.put(b"\0" * 0x100)
    e.u.mem_write(proc + 8, struct.pack("<Q", inp_obj))
    vd = proc + 0x18
    e.utlvec_at(vd, pack_positions(case["pos"]), 0x18)
    e.utlvec_at(vd + 0x18, [], 0x10)
    polys_in = e.utlvec([pack_poly(p, big) for p in case["polys"]], size)
    polys_out = e.utlvec([], size)
    a = case["args"]
    if fn == "stage":
        e.call(0x180073ba0, proc, polys_out, polys_in, ("d", a[0]), ("d", a[1]), ("d", a[2]), ("d", a[3]),
               ("d", a[4]), ("d", a[5]), a[6])
    elif fn == "vertex":
        e.call(0x18005ca90, polys_out, polys_in, vd, ("d", a[0]), ("d", a[1]), a[2])
    elif fn == "split":
        e.call(0x1800584f0, polys_out, polys_in, a[0], ("d", a[1]), vd)
    else:
        raise ValueError(fn)
    res = {
        "pos": unpack_positions(e.read_utlvec(vd, 0x18)),
        "polys": [unpack_poly(b) for b in e.read_utlvec(polys_out, size)],
    }
    res["hits"] = hits
    if fn != "stage":
        res["inp"] = [unpack_poly(b) for b in e.read_utlvec(polys_in, size)]
    return res


def run_join(e, case, hits):
    inp_obj = e.put(b"\0" * 0x200)
    e.utlvec_at(inp_obj + 0x90, [pack_markup(m) for m in case.get("markups", [])], 0x50)
    proc = e.put(b"\0" * 0x100)
    e.u.mem_write(proc + 8, struct.pack("<Q", inp_obj))
    vd = proc + 0x18
    e.utlvec_at(vd, pack_positions(case["pos"]), 0x18)
    e.utlvec_at(vd + 0x18, pack_records(case.get("recs", [])), 0x10)
    polys = e.utlvec([pack_poly_conn(e, p) for p in case["polys"]], 0x88)
    e.call(0x180072b50, proc, polys)
    return {
        "pos": unpack_positions(e.read_utlvec(vd, 0x18)),
        "recs": unpack_records(e.read_utlvec(vd + 0x18, 0x10)),
        "polys": [unpack_poly_conn(e, b) for b in e.read_utlvec(polys, 0x88)],
        "hits": hits,
    }


def run_psplit(e, case, hits):
    vd = e.put(b"\0" * 0x40)
    e.utlvec_at(vd, pack_positions(case["pos"]), 0x18)
    e.utlvec_at(vd + 0x18, pack_records(case.get("recs", [])), 0x10)
    polys = e.utlvec([pack_poly_conn(e, p) for p in case["polys"]], 0x88)
    # The list is a count followed by its ints in place (0x1800521d0: param_6[count + 1] = index, no grow).
    lst = 0 if case.get("list") is None else e.put(struct.pack("<i%di" % len(case["list"]), len(case["list"]),
                                                              *case["list"]) + b"\0" * 0x40)
    a, fn = case["args"], case["fn"]
    if fn == "corners":
        rax, _ = e.call(0x1800521d0, polys, vd, a[0], a[1], a[2], lst)
    elif fn == "cornerEdge":
        rax, _ = e.call(0x180051cb0, polys, vd, a[0], a[1], a[2], ("d", a[3]), lst)
    else:
        rax, _ = e.call(0x1800507e0, polys, vd, a[0], a[1], ("d", a[2]), a[3], ("d", a[4]), lst)
    return {
        "ret": struct.unpack("<i", struct.pack("<I", rax & 0xffffffff))[0],
        "pos": unpack_positions(e.read_utlvec(vd, 0x18)),
        "recs": unpack_records(e.read_utlvec(vd + 0x18, 0x10)),
        "polys": [unpack_poly_conn(e, b) for b in e.read_utlvec(polys, 0x88)],
        "list": None if not lst else list(struct.unpack_from("<%di" % struct.unpack("<i", e.rd(lst, 4))[0],
                                                             e.rd(lst + 4, 0x40))),
        "hits": hits,
    }


if __name__ == "__main__":
    cases = json.load(open(sys.argv[1]))
    out = [run(c) for c in cases]
    json.dump(out, open(sys.argv[2], "w"))
    for c, r in zip(cases, out):
        print(c["fn"], len(c["polys"]), "->", len(r["polys"]), "verts", len(c["pos"]) // 3, "->", len(r["pos"]) // 3,
              r["hits"])

"""modeldoc_defaults.py -- ModelDoc attribute defaults exactly as modeldoc_editor.dll captures them.

Hammer: FUN_1805e1930 builds the node registry (DAT_1819552b0 / DAT_1819552a8): it walks the getter list the
.CRT$XCU stubs push at DAT_1819552a0 (modeldoc_attrs.registry_getters), links each descriptor to its base by name
(desc+0x20, FUN_1807521a0 ORs the base's feature bits desc+0x4c into it), and for every type FUN_1807521c0 does not
drop (feature bits set and none in the game mask DAT_1818e1b04 = 0x40EB, FUN_1805e2ae0) calls
FUN_180752050(desc): factory desc+0x40 -> node, node vf7 (+0x38) attribute list, per attribute vf35 (+0x118)
"capture default" with the CModelDocAtom context, node vf 0xe8(1). The capture stores the default inside the
attribute object (bool +0x91, 4/8/12-byte values +0x94, string / vector / curve +0x98). Attribute objects are
shared by every class that lists them, so the last registry class that lists one wins.

Here: the same FUN_180752050 runs in unicorn (modeldoc_attrs.AttrRecorder) for every kept descriptor in registry
order, then every attribute object's default slot is decoded by the attribute's C++ type (RTTI base
CConcreteToolAttr*<T, Owner>):
  bool / int / uint / float      -> JSON scalars
  enum (W4...)                   -> the stored name: enum value i = item i of the attribute's choice table
                                    (GetValueString, e.g. 0x180886d00, indexes the static table by value), read
                                    from --enums ({attr address: {"items": [{"value": name}, ...]}}); without it the int
  Vec3 / QAngle / DegreeEuler    -> [x, y, z]; Vec2 -> [x, y]; Color -> [r, g, b, a]
  CUtlString                     -> string; CUtlVector<CUtlString> / <int> / <enum> -> arrays
  CPiecewiseCurve                -> the KV3 object the CPiecewiseCurve saver FUN_180ef9c90 writes
  struct                         -> {sub key: value}: attr vf11 (+0x58) variant, provider vf0 sub-attribute list
                                    (as FUN_180b028f0 does), each sub-attribute decoded by its own type
A cross-check reads every scalar / enum / string attribute again through its own getter (accessor *(attr+0x88):
+8 getter, +0x10 this adjust) on a fresh factory node of the last registry class that lists it.

usage: python modeldoc_defaults.py [--dll binaries/modeldoc_editor_20261124.dll] [--attrs out/modeldoc_attrs.json]
                                   [--enums out/modeldoc_enums.json] --out out/modeldoc_defaults.json
       (writes <out> and <out minus .json>_report.json)
"""
import argparse, json, os, struct, sys
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_XMM0
import modeldoc_attrs as M
from schema_dump import Image

CAPTURE = 0x180752050            # FUN_180752050(desc)
INIT_MODELDOC_LIB = 0x1818e1b10  # DAT_1818e1b10, checked by FUN_1805e2120 in the CModelDocNode ctor 0x1805f1fb0
GAME_MASK = 0x40EB               # DAT_1818e1b04 (FUN_1805e2ae0)
CAT = {}
ENUMS = {}

PRIM = {"M": "float", "_N": "bool", "H": "int", "I": "uint", "N": "double", "D": "char", "E": "uchar",
        "F": "short", "G": "ushort", "_J": "int64", "_K": "uint64"}


def vtype(v):
    """(accessor kind, value type) from the attribute's RTTI base .?AV?$CConcreteToolAttr<Kind>@<T>@V<Owner>@@@@."""
    b = v["bases"][0]
    kind, rest = b[len(".?AV?$CConcreteToolAttr"):].split("@", 1)
    for p in sorted(PRIM, key=len, reverse=True):
        if rest.startswith(p) and not rest.startswith("?"):
            return kind, PRIM[p]
    if rest.startswith("W4"):
        return kind, "enum:" + rest[2:].split("@")[0]
    if rest[0] in "VU":
        tail = "@V" + v["owner"] + "@@@@"
        return kind, rest[1:-len(tail)] if rest.endswith(tail) else rest[1:]
    return kind, "?" + rest


def registry_order(im, rec, q):
    """Names in FUN_1805e1930 order: getter list from the head, one entry per name (the registry keys on the
    lowercased name hash), minus the types FUN_1807521c0 drops."""
    by = {c["type_info"]["name"]: c["type_info"] for c in CAT["classes"].values() if c["type_info"].get("name")}
    for b in CAT.get("base_descriptors", {}).values():
        by.setdefault(b["name"], b)
    desc_of, names, seen = {}, [], set()
    for fn in M.registry_getters(im.img, im.base):
        if rec.run(fn, 0, 0):
            continue
        d = rec.u.reg_read(UC_X86_REG_RAX)
        n = rec.cstr(q(d + 8))
        if n.lower() in seen:
            continue
        seen.add(n.lower()); names.append(n); desc_of[n] = d

    def merged(n):
        f = 0
        while n:
            d = by.get(n)
            if not d:
                break
            f |= d.get("features", 0); n = d.get("base")
        return f
    keep = [n for n in names if not (merged(n) and not merged(n) & GAME_MASK)]
    return keep, desc_of, [n for n in names if n not in keep]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default="binaries/modeldoc_editor_20261124.dll")
    ap.add_argument("--attrs", default="out/modeldoc_attrs.json")
    ap.add_argument("--enums", default="out/modeldoc_enums.json")
    ap.add_argument("--out", required=True)
    # struct members' choice lists (modeldoc_structs.py): a struct value's enum members decode to their names too
    ap.add_argument("--structs", default="out/modeldoc_structs.json")
    ap.add_argument("--per-class", help="also write {class: {attr: value}} for each kept registry class's own factory "
                    "node, only entries that differ from the shared default")
    a = ap.parse_args()
    CAT.update(json.load(open(a.attrs)))
    if os.path.exists(a.enums):
        ENUMS.update(json.load(open(a.enums)))
    else:
        print("no enum table (%s): enums stay ints" % a.enums)
    if os.path.exists(a.structs):
        ENUMS.update(json.load(open(a.structs)).get("enums", {}))
    im = Image(a.dll)
    rec = Rec(im, 0x180bf5d90, 0x180bf5d24)
    G["im"] = im
    u = rec.u
    q = lambda x: struct.unpack("<Q", u.mem_read(x, 8))[0]
    i32 = lambda x: struct.unpack("<i", u.mem_read(x, 4))[0]
    f32 = lambda x: struct.unpack("<f", u.mem_read(x, 4))[0]
    u.mem_write(INIT_MODELDOC_LIB, b"\x01")
    order, desc_of, dropped = registry_order(im, rec, q)
    log = {"registry": len(order), "dropped": dropped, "capture_err": {}, "no_factory": []}
    lists = {}
    for cn, c in CAT["classes"].items():
        lst = rec.alloc(0x20)
        rec.run(int(c["build_attrs"], 16), 0, lst)
        n = i32(lst); mem = q(lst + 8)
        lists[c["type_info"].get("name")] = [q(mem + 8 * k) for k in range(n)] if mem and n > 0 else []
    last_class = {}
    for n in order:
        d = desc_of[n]
        if q(d + 0x40) == 0:
            log["no_factory"].append(n); continue
        err = rec.run(CAPTURE, d, 0)
        if err:
            log["capture_err"][n] = err
        for p in lists.get(n, []):
            last_class[p] = n
    G["rec"], G["q"], G["i32"], G["f32"], G["last_class"], G["desc_of"] = rec, q, i32, f32, last_class, desc_of
    out, how = {}, {}
    for ad, v in CAT["attrs"].items():
        p = int(ad, 16)
        kind, t = vtype(v)
        name = "%s.%s" % (v["owner"], v["key"])
        try:
            val = decode(rec, q, i32, f32, p, kind, t, ad)
        except Exception as e:  # noqa
            val = None; log.setdefault("decode_err", {})[name] = repr(e)
        out[name] = val
        how[name] = {"type": t, "kind": kind, "last_class": last_class.get(p)}
    chk = crosscheck(out, how)
    log["not_captured"] = sorted(k for k in out if not how[k]["last_class"])
    json.dump(out, open(a.out, "w"), indent=1)
    rep = os.path.splitext(a.out)[0] + "_report.json"
    json.dump({"log": log, "sub_attrs": G.get("sub"), "crosscheck": chk, "attrs": how, "unhandled_imports": rec.missing},
              open(rep, "w"), indent=1)
    if a.per_class:
        pc, pchk = per_class(order, lists, out)
        json.dump(pc, open(a.per_class, "w"), indent=1)
        print("per-class: %d classes differ, %d entries; getter re-read %d, mismatches %d"
              % (len(pc), sum(len(v) for v in pc.values()), pchk["checked"], len(pchk["mismatch"])))
        for k, v in list(pchk["mismatch"].items())[:10]:
            print("  ", k, v)
    print("registry %d (dropped %d), attrs %d, captured %d, capture errors %d, no factory %d; getter cross-check %d, "
          "mismatches %d" % (len(order), len(dropped), len(out), len(out) - len(log["not_captured"]),
                             len(log["capture_err"]), len(log["no_factory"]), chk["checked"], len(chk["mismatch"])))


class Rec(M.AttrRecorder):
    """AttrRecorder plus the tier0 string helpers the captures call (they returned 0 there)."""

    def _on_stub(self, uc, addr, size, data):
        name = self.imports.get(addr, "!").split("!", 1)[1]
        from unicorn.x86_const import UC_X86_REG_RCX as C, UC_X86_REG_RDX as D, UC_X86_REG_R8 as R8, UC_X86_REG_XMM0, UC_X86_REG_XMM1
        rcx, rdx, r8 = (uc.reg_read(r) for r in (C, D, R8))
        if name == "MemAlloc_StrDupFunc":
            s = self.cstr(rcx, 4096) or ""
            p = self.alloc(len(s.encode()) + 1); uc.mem_write(p, s.encode() + b"\0")
            return self._ret(p)
        if name == "?SetDirect@CUtlString@@QEAAXPEBDH@Z":
            s = bytes(uc.mem_read(rdx, r8)) if rdx and r8 else b""
            p = self.alloc(len(s) + 1); uc.mem_write(p, s + b"\0"); uc.mem_write(rcx, struct.pack("<Q", p))
            return self._ret(0)
        if name == "_V_strncpy":
            s = (self.cstr(rdx, 4096) or "").encode()[: max(r8 - 1, 0)]
            uc.mem_write(rcx, s + b"\0")
            return self._ret(rcx)
        if name == "V_stricmp_fast":
            a, b = (self.cstr(rcx, 4096) or "").lower(), (self.cstr(rdx, 4096) or "").lower()
            return self._ret((a > b) - (a < b) & 0xFFFFFFFFFFFFFFFF)
        if name == "V_atan2f":
            import math
            y = struct.unpack("<f", struct.pack("<I", uc.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFF))[0]
            x = struct.unpack("<f", struct.pack("<I", uc.reg_read(UC_X86_REG_XMM1) & 0xFFFFFFFF))[0]
            uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", struct.pack("<f", math.atan2(y, x)))[0])
            return self._ret(0)
        return super()._on_stub(uc, addr, size, data)

G = {}


def rtti_bases(im, vtab):
    col = im.q(vtab - 8) if im.ok(vtab - 8) else 0
    if not (col and im.ok(col)):
        return []
    chd = im.base + struct.unpack_from("<I", im.img, col - im.base + 16)[0]
    nb, arr = struct.unpack_from("<II", im.img, chd - im.base + 8)
    out = []
    for k in range(nb):
        bcd = im.base + struct.unpack_from("<I", im.img, arr + 4 * k)[0]
        btd = im.base + struct.unpack_from("<I", im.img, bcd - im.base)[0]
        out.append(im.s(btd + 16))
    return out


def struct_value(p, a):
    """Struct attribute: attr vf11 (+0x58) gives the struct variant (e.g. 0x1808e2e30: {type, name, hash, value,
    provider = attr+0x2f0}); provider vf0 lists the sub-attributes, as FUN_180b028f0 does; each sub-attribute's
    default slot was filled by the same capture recursion. Decoded by each sub-attribute's own type."""
    rec, q = G["rec"], G["q"]
    u = rec.u
    # a caller's context, used once (an element of a struct's member array: the struct value as its context)
    ctx = G.pop("ctx_once", None)
    node = None
    if ctx is None:
        cls = G.get("cls_override") or G["last_class"].get(p)
        if not cls:
            return None
        d = G["desc_of"][cls]
        if rec.run(q(d + 0x40), 0, 0):
            return {"_error": "factory"}
        node = u.reg_read(UC_X86_REG_RAX)
        ctx = rec.alloc(0x28)
        name = rec.alloc(16); u.mem_write(name, b"CModelDocAtom\0")
        u.mem_write(ctx, struct.pack("<QQIIQQ", node, name, 0x5801818e, 0, node, node + 8)[:0x28])
    var = rec.alloc(0x28)
    vf11 = q(q(p) + 0x58)
    if rec.call(vf11, p, var, ctx):
        return {"_error": "vf11"}
    prov = q(var + 0x20)
    if not prov:
        return {"_error": "no provider"}
    lst = rec.alloc(0x18); buf = rec.alloc(0x200)
    u.mem_write(lst, struct.pack("<iiQiI", 0, 0, buf, 0x20, 0x80000000))
    if rec.call(q(q(prov)), prov, var, lst):
        return {"_error": "provider"}
    n = G["i32"](lst); mem = q(lst + 8)
    res = {}
    im = G["im"]
    for k in range(n):
        sp = q(mem + 8 * k)
        bases = rtti_bases(im, q(sp))
        sv = {"bases": bases[1:], "owner": rec.cstr(q(sp + 0x10)) or ""}
        kind, t = vtype(sv)
        res[rec.cstr(q(sp + 8))] = decode(rec, q, G["i32"], G["f32"], sp, kind, t, hex(sp))
        acc = q(sp + 0x88)
        G.setdefault("sub", {})["%s.%s" % (hex(p), rec.cstr(q(sp + 8)))] = {"attr": hex(sp), "type": t, "getter": hex(q(acc + 8)) if acc else None, "adj": G["i32"](acc + 0x10) if acc else None, "value_ptr": hex(q(var + 0x18)), "node": hex(node) if node else None}
    return res


def node_ctx(cls):
    rec, q = G["rec"], G["q"]
    if rec.run(q(G["desc_of"][cls] + 0x40), 0, 0):
        return None, None
    node = rec.u.reg_read(UC_X86_REG_RAX)
    ctx = rec.alloc(0x28)
    name = rec.alloc(16); rec.u.mem_write(name, b"CModelDocAtom\0")
    rec.u.mem_write(ctx, struct.pack("<QQIIQQ", node, name, 0x5801818e, 0, node, node + 8)[:0x28])
    return node, ctx


SCALAR = lambda t: t in ("bool", "int", "uint", "float") or t.startswith("enum:") or t.startswith("CUtlString")


def getter_value(a, t, node):
    """The attribute's value on <node> through its own getter (accessor *(attr+0x88): +8 getter, +0x10 adjust)."""
    rec, q, i32 = G["rec"], G["q"], G["i32"]
    u = rec.u
    p = int(a, 16)
    acc = q(p + 0x88); getter = q(acc + 8); adj = i32(acc + 0x10)
    err = rec.call(getter, node + adj, rec.alloc(0x40))
    rax = u.reg_read(UC_X86_REG_RAX); x0 = u.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFF
    if err:
        return "ERR " + err
    if t == "bool":
        return bool(rax & 0xFF)
    if t.startswith("enum:"):
        return enum_name(a, struct.unpack("<i", struct.pack("<I", rax & 0xFFFFFFFF))[0])
    if t == "int":
        return struct.unpack("<i", struct.pack("<I", rax & 0xFFFFFFFF))[0]
    if t == "uint":
        return rax & 0xFFFFFFFF
    if t == "float":
        return struct.unpack("<f", struct.pack("<I", x0))[0]
    return (rec.cstr(rax) or "") if rax else ""


def same(x, y):
    return json.dumps(x, sort_keys=True) == json.dumps(y, sort_keys=True) or (
        isinstance(x, float) and isinstance(y, float) and x != x and y != y)


def per_class(order, lists, out):
    """Per-class constructor values. For each kept registry class with a factory, Hammer's capture FUN_180752050 is
    run for that class alone: it makes a fresh factory node and stores every listed attribute's getter value (accessor
    vf0) in the attribute's default slot, recursing into struct sub-attributes; the slots are decoded as for the shared
    defaults. Scalars / enums / strings are then read a second time straight through their getter on another fresh
    node of the class and must agree. Only values that differ from the shared default (last class wins) are kept.
    The slots are restored by re-running the capture in registry order at the end."""
    rec, q, i32, f32 = G["rec"], G["q"], G["i32"], G["f32"]
    res, chk = {}, {"checked": 0, "mismatch": {}}
    for n in order:
        d = G["desc_of"][n]
        if q(d + 0x40) == 0 or rec.run(CAPTURE, d, 0):
            continue
        G["cls_override"] = n
        node, _ = node_ctx(n)
        diff = {}
        for p in lists.get(n, []):
            a = hex(p); v = CAT["attrs"].get(a)
            if not v:
                continue
            kind, t = vtype(v)
            name = "%s.%s" % (v["owner"], v["key"])
            val = decode(rec, q, i32, f32, p, kind, t, a)
            if SCALAR(t) and node is not None:
                g = getter_value(a, t, node)
                chk["checked"] += 1
                if not same(g, val):
                    chk["mismatch"]["%s/%s" % (n, name)] = {"capture": val, "getter": g}
            if not same(val, out[name]):
                diff[name] = val
        G["cls_override"] = None
        if diff:
            res[n] = diff
    for n in order:          # restore the shared (last class wins) slots
        d = G["desc_of"][n]
        if q(d + 0x40):
            rec.run(CAPTURE, d, 0)
    return res, chk


def crosscheck(out, how):
    """Read each scalar attribute again through its own getter (accessor *(attr+0x88): +8 getter, +0x10 this adjust)
    on a fresh node of the last registry class listing it, and each enum through its GetValueString (attr vf 0x1b0,
    e.g. 0x180886d00, which indexes the static name table by the value)."""
    rec, q, i32 = G["rec"], G["q"], G["i32"]
    u = rec.u
    res = {"checked": 0, "mismatch": {}, "skipped": 0}
    for a, v in CAT["attrs"].items():
        p = int(a, 16)
        name = "%s.%s" % (v["owner"], v["key"])
        t, cls = how[name]["type"], how[name]["last_class"]
        if not cls or not (t in ("bool", "int", "uint", "float") or t.startswith("enum:") or t.startswith("CUtlString")):
            res["skipped"] += 1; continue
        node, ctx = node_ctx(cls)
        if node is None:
            res["skipped"] += 1; continue
        if False:
            pass
        else:
            acc = q(p + 0x88); getter = q(acc + 8); adj = i32(acc + 0x10)
            buf = rec.alloc(0x40)
            err = rec.call(getter, node + adj, buf)
            rax = u.reg_read(UC_X86_REG_RAX); x0 = u.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFF
            if err:
                got = "ERR " + err
            elif t == "bool":
                got = bool(rax & 0xFF)
            elif t.startswith("enum:"):
                got = enum_name(a, struct.unpack("<i", struct.pack("<I", rax & 0xFFFFFFFF))[0])
            elif t == "int":
                got = struct.unpack("<i", struct.pack("<I", rax & 0xFFFFFFFF))[0]
            elif t == "uint":
                got = rax & 0xFFFFFFFF
            elif t == "float":
                got = struct.unpack("<f", struct.pack("<I", x0))[0]
            else:
                got = (rec.cstr(rax) or "") if rax else ""
            want = out[name]
        res["checked"] += 1
        if got != want and not (isinstance(got, float) and isinstance(want, float) and got != got and want != want):
            res["mismatch"][name] = {"capture": want, "getter": got}
    return res


def cvec(rec, q, i32, base):
    """CUtlVector {int size; T* mem; int alloc; int flags} (modeldoc_attrs.py docstring)."""
    n = i32(base); mem = q(base + 8)
    return n, mem


def enum_name(a, v):
    e = ENUMS.get(a)
    if not e or not e["items"]:
        return v
    if 0 <= v < len(e["items"]):
        return e["items"][v]["value"]
    return v


def decode(rec, q, i32, f32, p, kind, t, a):
    u = rec.u
    if t == "bool":
        return bool(u.mem_read(p + 0x91, 1)[0])
    if t in ("int",):
        return i32(p + 0x94)
    if t == "uint":
        return struct.unpack("<I", u.mem_read(p + 0x94, 4))[0]
    if t == "float":
        return f32(p + 0x94)
    if t.startswith("enum:"):
        return enum_name(a, i32(p + 0x94))
    if t.startswith("Color"):
        return list(u.mem_read(p + 0x94, 4))
    if t.startswith("?$Vec3D@M") or t.startswith("QAngle") or t.startswith("DegreeEuler"):
        return [f32(p + 0x94 + 4 * k) for k in range(3)]
    if t.startswith("?$Vec2D@M"):
        return [f32(p + 0x94 + 4 * k) for k in range(2)]
    if t.startswith("CUtlString"):
        s = q(p + 0x98)
        return rec.cstr(s) if s else ""
    if t.startswith("?$CUtlVector@VCUtlString"):
        n, mem = cvec(rec, q, i32, p + 0x98)
        return [rec.cstr(q(mem + 8 * k)) or "" for k in range(n)] if mem and n > 0 else []
    if t.startswith("?$CUtlVector@HH") or t.startswith("?$CUtlVector@W4"):
        n, mem = cvec(rec, q, i32, p + 0x98)
        return [i32(mem + 4 * k) for k in range(n)] if mem and n > 0 else []
    if t.startswith("?$CUtlVector@"):
        n, mem = cvec(rec, q, i32, p + 0x98)
        if n == 0:
            return []
        return {"_unsized_elements": n}
    if t.startswith("CPiecewiseCurve"):
        # KV3 layout from the CPiecewiseCurve saver FUN_180ef9c90: m_spline (16-byte points, FUN_180ef9e10 x, y,
        # m_flSlopeIncoming, m_flSlopeOutgoing), m_tangents (8-byte {in, out}, names from the 0x18170ae30 table via
        # FUN_180ef8be0), m_vDomainMins +0x30, m_vDomainMaxs +0x38 (float2)
        b = p + 0x98
        TAN = ["CURVE_TANGENT_LINEAR", "CURVE_TANGENT_SPLINE", "CURVE_TANGENT_FREE", "CURVE_TANGENT_MIRROR",
               "CURVE_TANGENT_SINE", "CURVE_TANGENT_FLAT"]
        n, mem = cvec(rec, q, i32, b)
        spl = [dict(zip(("x", "y", "m_flSlopeIncoming", "m_flSlopeOutgoing"), [f32(mem + 16 * k + 4 * j) for j in range(4)])) for k in range(n)] if mem and n > 0 else []
        n2, mem2 = cvec(rec, q, i32, b + 0x18)
        tn = lambda v: TAN[v] if 0 <= v < 6 else v
        tg = [{"m_nIncomingTangent": tn(i32(mem2 + 8 * k)), "m_nOutgoingTangent": tn(i32(mem2 + 8 * k + 4))} for k in range(n2)] if mem2 and n2 > 0 else []
        return {"m_spline": spl, "m_tangents": tg, "m_vDomainMins": [f32(b + 0x30), f32(b + 0x34)],
                "m_vDomainMaxs": [f32(b + 0x38), f32(b + 0x3c)]}
    if G:
        return struct_value(p, a)
    return {"_raw98": bytes(u.mem_read(p + 0x98, 0x40)).hex()}


if __name__ == "__main__":
    main()

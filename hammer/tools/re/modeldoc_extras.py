"""modeldoc_extras.py -- the keys each ModelDoc node class's own save (node vf 52, +0x1a0) writes for a fresh node,
by running modeldoc_editor.dll's own save code.

Hammer: the document writer FUN_1805e4db0 writes each node through the polymorphic writer FUN_180af1410 (mode 2:
`_class`) and node vf 52 (base 0x1805f6420: name, note, dynamic_attributes, children, the slot-7 attributes; an
override calls the base first, then writes its own keys). vf 52 takes (node, save context); the context's +0x120 is
the KeyValues3 table being written (FUN_180af16f0 pushes it).

Here, for every kept registry class with a factory (registry order as modeldoc_defaults.registry_order): factory
desc+0x40 -> fresh node; a save context (ctor FUN_180af0630) whose current table is a fresh KeyValues3 (FUN_180ade8d0
+ FUN_180aecfc0, as FUN_1805e50b0 makes it, set to a table by FUN_180af1410 mode 1); then the class's vf 52 runs in
unicorn. Member creation FUN_180aee540(table, {hash, -1, name}) and array append FUN_180ae01c0(array) are hooked
(entry + return) to learn the tree in write order; values are read from the finished KeyValues3 nodes:
byte0 bits 2..5 = type (1 null, 2 bool, 3 int64, 4 uint64, 5 double, 6 string, 8 array, 9 table), +8 = value / data.
The base save 0x1805f6420 is run on the same node too; the keys it writes are dropped, what is left are the class
extras, in write order (overrides call the base first, so they come after the attributes).

usage: python modeldoc_extras.py [--dll binaries/modeldoc_editor_20261124.dll] [--attrs out/modeldoc_attrs.json]
                                 --out out/modeldoc_extras.json   (also writes <out>_all.json with every key)
"""
import argparse, json, struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP
import modeldoc_attrs as M
from schema_dump import Image
import modeldoc_defaults as D

VF_SAVE = 0x1a0
KV_MEMBER = 0x180aee540     # FUN_180aee540(table, key) -> member (created)
KV_MEMBER2 = 0x180ae2c10    # FUN_180ae2c10(table, key, created*) -> member (find or create; extra_data, ExtractMotion)
KV_APPEND = 0x180ae01c0     # FUN_180ae01c0(array) -> new element
KV_INIT = 0x180ade8d0       # KeyValues3 holder ctor (FUN_1805e50b0)
KV_ROOT = 0x180aecfc0
CTX_CTOR = 0x180af0630
CTX_SET = 0x180af1410       # (ctx, kv, mode 1 = table)
CTX_PUSH = 0x180af16f0
BASE_SAVE = 0x1805f6420     # CModelDocNode vf 52


class Rec(D.Rec):
    """modeldoc_defaults.Rec plus the tier0 CBufferString members the savers use to format enum names
    (e.g. IKChain FUN_18060a4c0: CBufferString::Insert of the IKSOLVER_* table name). CBufferString = {int length;
    uint flags (bit 30: inline buffer at +8, else heap pointer at +8); ...}."""

    def _bs_get(self, p):
        n, fl = struct.unpack("<iI", self.u.mem_read(p, 8))
        if fl & 0x40000000:
            return bytes(self.u.mem_read(p + 8, max(n, 0)))
        ptr = struct.unpack("<Q", self.u.mem_read(p + 8, 8))[0]
        return bytes(self.u.mem_read(ptr, max(n, 0))) if ptr and n > 0 else b""

    def _bs_set(self, p, b):
        q = self.alloc(len(b) + 1)
        self.u.mem_write(q, b + b"\0")
        self.u.mem_write(p, struct.pack("<iIQ", len(b), (len(b) + 1) & 0x3fffffff, q))
        return q

    def _on_stub(self, uc, addr, size, data):
        name = self.imports.get(addr, "!").split("!", 1)[1]
        from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9
        rcx, rdx, r8, r9 = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        if name == "?Insert@CBufferString@@QEAAPEBDHPEBDH_N@Z":
            old = self._bs_get(rcx); pos = max(0, min(rdx & 0xFFFFFFFF, len(old)))
            s = (self.cstr(r8, 4096) or "").encode() if r8 else b""
            n = r9 & 0xFFFFFFFF
            if n != 0xFFFFFFFF:
                s = s[:n]
            return self._ret(self._bs_set(rcx, old[:pos] + s + old[pos:]))
        if name == "?Purge@CBufferString@@QEAAXH@Z":
            self.u.mem_write(rcx, struct.pack("<i", 0))
            return self._ret(0)
        if name == "?ToLowerFast@CBufferString@@QEAAXH@Z":
            self._bs_set(rcx, self._bs_get(rcx).lower())
            return self._ret(0)
        return super()._on_stub(uc, addr, size, data)


class Tracer:
    def __init__(self, rec):
        self.rec, self.u = rec, rec.u
        self.pending = {}       # return-site rsp -> (kind, parent, key)
        self.children = {}      # kv -> [(key or index, child kv)]
        self.ret_sites = set()
        self.u.hook_add(UC_HOOK_CODE, self._entry, begin=KV_MEMBER, end=KV_MEMBER)
        self.u.hook_add(UC_HOOK_CODE, self._entry, begin=KV_APPEND, end=KV_APPEND)
        self.u.hook_add(UC_HOOK_CODE, self._entry, begin=KV_MEMBER2, end=KV_MEMBER2)

    def q(self, a):
        return struct.unpack("<Q", self.u.mem_read(a, 8))[0]

    def _entry(self, uc, addr, size, data):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = self.q(rsp)
        par = uc.reg_read(UC_X86_REG_RCX)
        key = None
        if addr in (KV_MEMBER, KV_MEMBER2):
            key = self.rec.cstr(self.q(uc.reg_read(UC_X86_REG_RDX) + 8)) or "?"
        self.pending[(ret, rsp + 8)] = (par, key)
        if ret not in self.ret_sites:
            self.ret_sites.add(ret)
            uc.hook_add(UC_HOOK_CODE, self._any, begin=ret, end=ret)

    def _any(self, uc, addr, size, data):
        if addr not in self.ret_sites:
            return
        k = (addr, uc.reg_read(UC_X86_REG_RSP))
        if k in self.pending:
            par, key = self.pending.pop(k)
            lst = self.children.setdefault(par, [])
            if any(c == uc.reg_read(UC_X86_REG_RAX) for _, c in lst):
                return
            lst.append((key if key is not None else len(lst), uc.reg_read(UC_X86_REG_RAX)))

    def _try(self, p, n):
        try:
            return bytes(self.u.mem_read(p, n)).hex()
        except Exception:  # noqa
            return None

    def value(self, kv, depth=0):
        u = self.u
        hdr = self.q(kv)
        tf = (hdr >> 2) & 0xFF          # FUN_180ae8700: type byte (low nibble base type, high nibble variant)
        t = tf & 0xF
        if tf == 0x16:                  # FUN_180aefb20: strings shorter than 8 chars are stored inline at +8
            return bytes(u.mem_read(kv + 8, 8)).split(b"\0")[0].decode("utf-8", "replace")
        if t == 8 and tf != 8:          # packed arrays: count in header bits 34..38 (FUN_180ae4530)
            n = (hdr >> 34) & 0x1F
            if tf == 0x48:              # float32 elements at *(+8) (Vec3, matrices: identity reads 1,0,0,0 ...)
                p = self.q(kv + 8)
                return [{"double": x} for x in struct.unpack("<%df" % n, u.mem_read(p, 4 * n))] if n else []
            if tf == 0x88:              # uint8 elements inline at +8 (Color [r, g, b(, a)])
                return [{"int": x} for x in u.mem_read(kv + 8, n)]
            if n == 0:
                return []
            return {"_type": hex(tf), "_n": n, "_raw": self._try(self.q(kv + 8), n * 8)}
        if tf not in (1, 2, 3, 4, 5, 6, 8, 9):
            return {"_type": hex(tf), "_raw": self._try(kv, 16)}
        if t == 9:
            out = {}
            for k, c in self.children.get(kv, []):
                out[k] = self.value(c, depth + 1)
            return out
        if t == 8:
            return [self.value(c, depth + 1) for _, c in self.children.get(kv, [])]
        if t == 1:
            return None
        if t == 2:
            return bool(u.mem_read(kv + 8, 1)[0])
        if t == 3:
            return {"int": struct.unpack("<q", u.mem_read(kv + 8, 8))[0]}
        if t == 4:
            return {"uint": struct.unpack("<Q", u.mem_read(kv + 8, 8))[0]}
        if t == 5:
            return {"double": struct.unpack("<d", u.mem_read(kv + 8, 8))[0]}
        if t == 6:
            p = self.q(kv + 8)
            return self.rec.cstr(p, 4096) if p else ""
        return {"_type": t, "_raw": bytes(u.mem_read(kv, 16)).hex()}


def save(rec, tr, fn, node, errs, tag):
    """Run a node save fn(node, ctx) into a fresh KeyValues3 table; return {key: value} in write order."""
    u = rec.u
    holder = rec.alloc(0x1400)
    rec.run(KV_INIT, holder, 0)
    rec.run(KV_ROOT, holder, 0)
    kv = u.reg_read(UC_X86_REG_RAX)
    ctx = rec.alloc(0x400)
    rec.run(CTX_CTOR, ctx, 0)
    rec.call(CTX_SET, ctx, kv, 1)
    rec.run(CTX_PUSH, ctx, kv)
    tr.children.clear(); tr.pending.clear()
    err = rec.run(fn, node, ctx)
    if err:
        errs[tag] = err
    t = tr.value(kv)
    return t if isinstance(t, dict) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default="binaries/modeldoc_editor_20261124.dll")
    ap.add_argument("--attrs", default="out/modeldoc_attrs.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    D.CAT.update(json.load(open(a.attrs)))
    cat = D.CAT
    im = Image(a.dll)
    rec = Rec(im, 0x180bf5d90, 0x180bf5d24)
    u = rec.u
    q = lambda x: struct.unpack("<Q", u.mem_read(x, 8))[0]
    u.mem_write(D.INIT_MODELDOC_LIB, b"\x01")
    order, desc_of, _ = D.registry_order(im, rec, q)
    vt_of, keys_of = {}, {}
    for c in cat["classes"].values():
        n = c["type_info"].get("name")
        vt_of[n] = int(c["vtable"], 16)
        keys_of[n] = {cat["attrs"][p]["key"] for p in c["attrs"]}
        lst = rec.alloc(0x20)
        rec.run(int(c["build_attrs"], 16), 0, lst)   # build the guarded attribute statics
    tr = Tracer(rec)
    allk, extras, errs = {}, {}, {}
    for n in order:
        d = desc_of[n]
        if q(d + 0x40) == 0 or n not in vt_of:
            continue
        if rec.run(q(d + 0x40), 0, 0):
            errs[n] = "factory"; continue
        node = u.reg_read(UC_X86_REG_RAX)
        tree = save(rec, tr, im.q(vt_of[n] + VF_SAVE), node, errs, n)
        base = save(rec, tr, BASE_SAVE, node, errs, n + " (base)")
        allk[n] = list(tree.items())
        ex = [[k, v] for k, v in tree.items() if k not in base]
        if ex:
            extras[n] = ex
    json.dump(extras, open(a.out, "w"), indent=1)
    json.dump({"all_keys": allk, "errors": errs, "unhandled_imports": rec.missing},
              open(a.out.rsplit(".json", 1)[0] + "_all.json", "w"), indent=1)
    print("classes run %d, with extras %d, errors %d" % (len(allk), len(extras), len(errs)))
    for k, v in errs.items():
        print("  err", k, v)


if __name__ == "__main__":
    main()

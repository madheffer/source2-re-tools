"""schema_defaults.py -- each schema class's default values, by running its MGetKV3ClassDefaults.

A class's MGetKV3ClassDefaults metadata holds a function that, once per process (thread-safe static,
_Init_thread_header/_footer), constructs a default instance on its stack and serializes it to KV3
through one helper (particles.dll 20261124: 0x180100ae0(kv out, &object ptr, class info)). The
function returns 0 for classes without defaults (shared stub 0x18001fed0).

Here the function runs in unicorn (schema_types.Recorder: image mapped, imports return 0) with a fake
TEB whose TLS epoch makes every guarded static initialise. The serializer is hooked: its second
argument names the constructed object, which is copied out and the run stopped. decode() then reads
that memory through the schema (field offsets and types), so every default comes from the
constructor's own stores.
"""
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_GS_BASE, UC_X86_REG_RDX, UC_X86_REG_RSP

import schema_types as st

TEB = 0x7400_0000_0000


class Stop(Exception):
    pass


def find_serializer(im, fns):
    """The serializers: what each defaults function calls right after fetching the class info
    (GI, particles 0x1804236b0, the callee whose result goes to r8) with rdx = &object on its frame.
    Most classes share one (0x180100ae0); CParticleSystemDefinition has its own (0x1800e31c0)."""
    import capstone
    import collections
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    bodies = []
    gi = collections.Counter()
    for fn in fns:
        ins = []
        for i in md.disasm(im.img[fn - im.base: fn - im.base + 0x3000], fn):
            if i.mnemonic == "int3":
                break
            ins.append(i)
        bodies.append(ins)
        for k, i in enumerate(ins[:-3]):
            if i.mnemonic == "call" and i.op_str.startswith("0x") and any(
                    j.mnemonic == "mov" and j.op_str in ("r8, rax", "rdx, rax") for j in ins[k + 1:k + 4]):
                gi[int(i.op_str, 16)] += 1
    g = gi.most_common(1)[0][0]
    ser = collections.Counter()
    for ins in bodies:
        for k, i in enumerate(ins):
            if i.mnemonic == "call" and i.op_str == hex(g):
                for j in ins[k + 1:k + 10]:
                    if j.mnemonic == "call":
                        if j.op_str.startswith("0x") and any(x.op_str.startswith("rdx, [rsp") and x.mnemonic == "lea"
                                                             for x in ins[k + 1:ins.index(j)]):
                            ser[int(j.op_str, 16)] += 1
                        break
    return sorted(ser)


class Defaults:
    def __init__(self, im, serializers):
        self.im = im
        self.r = st.Recorder(im)
        u = self.r.u
        u.mem_map(TEB, 0x10000)
        tls = TEB + 0x1000
        block = TEB + 0x2000
        u.mem_write(TEB + 0x58, struct.pack("<Q", tls))
        u.mem_write(tls, struct.pack("<Q", block) * 64)
        u.mem_write(block + 0x1988, struct.pack("<i", -0x80000000))
        u.reg_write(UC_X86_REG_GS_BASE, TEB)
        self.hit = None
        self.fn = None
        for a in serializers:
            u.hook_add(UC_HOOK_CODE, self._on_ser, begin=a, end=a)

    def _on_ser(self, uc, addr, size, data):
        sp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", uc.mem_read(sp, 8))[0]
        # the first serialization in the run is this class's (nested guarded statics only build
        # schema pointers); defaults fns that delegate to a builder call it from outside their range
        if self.hit is None:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            self.hit = struct.unpack("<Q", uc.mem_read(rdx, 8))[0]
            uc.emu_stop()

    def run(self, fn, size):
        self.hit, self.fn = None, fn
        err = self.r.call(fn)
        if self.hit is None:
            return None, err or "serializer not reached"
        return bytes(self.r.u.mem_read(self.hit, max(size, 8))), None


class Decoder:
    """Reads an object's memory through the schema."""

    def __init__(self, classes, enums, read):
        self.classes, self.enums, self.read = classes, enums, read

    def value(self, mem, off, t):
        u = lambda f, n: struct.unpack_from(f, mem, off)[0] if off + n <= len(mem) else None
        if t in ("float32",):
            v = u("<f", 4)
            return round(v, 6) if v is not None else None
        if t in ("int32", "ParticleAttributeIndex_t"):
            return u("<i", 4)
        if t == "uint32":
            return u("<I", 4)
        if t == "int16":
            return u("<h", 2)
        if t == "uint16":
            return u("<H", 2)
        if t in ("int8",):
            return u("<b", 1)
        if t == "uint8":
            return u("<B", 1)
        if t == "bool":
            b = u("<B", 1)
            return None if b is None else bool(b)
        if t == "float64":
            return u("<d", 8)
        if t in ("int64",):
            return u("<q", 8)
        if t in ("uint64",):
            return u("<Q", 8)
        if t in ("Vector", "QAngle"):
            return [round(x, 6) for x in struct.unpack_from("<3f", mem, off)] if off + 12 <= len(mem) else None
        if t in ("Vector2D",):
            return [round(x, 6) for x in struct.unpack_from("<2f", mem, off)]
        if t in ("Vector4D",):
            return [round(x, 6) for x in struct.unpack_from("<4f", mem, off)]
        if t == "Color":
            return list(mem[off:off + 4])
        if t.startswith("char[") and t.endswith("]"):
            n = int(t[5:-1])
            raw = mem[off:off + n]
            return raw.split(b"\0", 1)[0].decode("utf-8", "replace")
        if t in ("CUtlString", "CUtlSymbolLarge", "CGlobalSymbol"):
            p = u("<Q", 8)
            return self.read_str(p) if p else ""
        if t.startswith("CStrongHandle<") or t.startswith("CWeakHandle<"):
            p = u("<Q", 8)
            return "" if not p else {"handle": hex(p)}
        if t.startswith("CUtlVector<") or t.startswith("CUtlLeanVector<"):
            n = u("<i", 4)
            return [] if not n else {"count": n}
        if t in self.enums:
            e = self.enums[t]
            v = struct.unpack_from({1: "<b", 2: "<h", 4: "<i", 8: "<q"}[e["size"]], mem, off)[0]
            for it in e["items"]:
                if it["value"] == v:
                    return it["name"]
            return v
        if t in self.classes:
            return self.obj(mem, off, t)
        return None

    def read_str(self, p):
        try:
            raw = self.read(p, 512)
        except Exception:
            return {"ptr": hex(p)}
        return raw.split(b"\0", 1)[0].decode("utf-8", "replace")

    def obj(self, mem, off, name, depth=0):
        c = self.classes[name]
        out = {}
        for b in c["bases"]:
            if b["name"] in self.classes and depth < 12:
                out.update(self.obj(mem, off + b["offset"], b["name"], depth + 1))
        for f in c["fields"]:
            if f["type"] and not f["type"].startswith("bitfield"):
                v = self.value(mem, off + f["offset"], f["type"])
                if v is not None:
                    out[f["name"]] = v
        return out


def fill(im, libs):
    """Adds "defaults" to every class with a MGetKV3ClassDefaults function."""
    classes = {c["name"]: c for l in libs for c in l["classes"]}
    enums = {e["name"]: e for l in libs for e in l["enums"]}
    fns = {}
    for c in classes.values():
        for m in c["metadata"]:
            if m["name"] == "MGetKV3ClassDefaults" and isinstance(m["value"], dict) and "q" in m["value"]:
                fns[c["name"]] = int(m["value"]["q"], 16)
    ser = find_serializer(im, fns.values())
    dd = Defaults(im, ser)
    dec = Decoder(classes, enums, lambda p, n: bytes(dd.r.u.mem_read(p, n)))
    ok = 0
    for name, fn in fns.items():
        c = classes[name]
        mem, err = dd.run(fn, c["size"])
        if mem is None:
            c["defaults_error"] = err
            continue
        c["defaults"] = dec.obj(mem, 0, name)
        ok += 1
    return [hex(x) for x in ser], ok, len(fns)

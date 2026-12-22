"""sp_defaults.py -- every smartprops.dll (20261124) schema class's constructor defaults, by running its
MGetKV3ClassDefaults function in unicorn (schema_defaults.Defaults) and reading the constructed object.

On top of schema_defaults this
* makes every thread-safe static initialise: the TLS block reads INT_MIN (the epoch the guards compare against sits
  at block + 0x10 here) and _Init_thread_header (0x1800ac044, the dll's own CRT copy) is replaced by "*guard = -1",
* gives the tier0 imports the constructors call real bodies: UtlVectorMemory_CalcNewAllocationCount returns the new
  size, UtlVectorMemory_Alloc reallocates, CUtlString::Set copies the string,
* decodes CSmartPropAttribute* fields itself: the attribute (+0xc data type, +0x18 mode, +0x28 component count, +0x30
  components of 0x18: KV3 value + kind byte at +0x10) and the KV3 values (header type bits 2..5, subtype bits 10..17).

python sp_defaults.py <out.json>
"""
import json
import struct
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RSP, UC_X86_REG_RIP  # noqa: E402

import schema_defaults as sd  # noqa: E402
from schema_dump import Image  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MAIN = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))
DLL = os.path.join(MAIN, "tools/re/binaries/smartprops_20261124.dll")
SCHEMA = os.path.join(MAIN, "tools/re/out/smartprops_schema.json")
SERIALIZER = 0x1800246d0
INIT_THREAD_HEADER = 0x1800ac044


def main(out):
    im = Image(DLL)
    d = sd.Defaults(im, [SERIALIZER])
    u, rec = d.r.u, d.r
    u.mem_write(sd.TEB + 0x2000, struct.pack("<i", -0x80000000) * 0x400)

    def ret(uc, value=None):
        sp = uc.reg_read(UC_X86_REG_RSP)
        rip = struct.unpack("<Q", uc.mem_read(sp, 8))[0]
        uc.reg_write(UC_X86_REG_RSP, sp + 8)
        uc.reg_write(UC_X86_REG_RIP, rip)
        if value is not None:
            from unicorn.x86_const import UC_X86_REG_RAX
            uc.reg_write(UC_X86_REG_RAX, value)

    def hdr(uc, a, s, _):
        uc.mem_write(uc.reg_read(UC_X86_REG_RCX), struct.pack("<i", -1))
        ret(uc)
    u.hook_add(UC_HOOK_CODE, hdr, begin=INIT_THREAD_HEADER, end=INIT_THREAD_HEADER)

    by_name = {v.split("!", 1)[1]: k for k, v in rec.imports.items()}
    unknown = set()
    mine = {}

    def stub(uc, addr, size, _):
        name = mine.get(addr)
        if name is None:
            return
        n = name.split("!", 1)[1]
        rcx, rdx, r8, r9 = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        if "UtlVectorMemory_CalcNewAllocationCount" in n:
            ret(uc, r8 & 0xffffffff)
        elif "UtlVectorMemory_Alloc" in n:
            p = rec.alloc(r8)
            if rcx in rec.sizes:
                uc.mem_write(p, bytes(uc.mem_read(rcx, min(rec.sizes[rcx], r8))))
            ret(uc, p)
        elif "CUtlString" in n and "Set" in n:
            s = b""
            if rdx:
                s = bytes(uc.mem_read(rdx, 512)).split(b"\0", 1)[0]
            p = rec.alloc(len(s) + 1)
            uc.mem_write(p, s + b"\0")
            uc.mem_write(rcx, struct.pack("<Q", p))
            ret(uc, rcx)
        else:
            unknown.add(n)
            ret(uc, 0)
    # the recorder's own stub hook answers every import with 0; the imports handled here get their own stubs
    MINE = 0x7600_0000_0000
    u.mem_map(MINE, 0x10000)
    u.mem_write(MINE, b"\xc3" * 0x10000)
    pe = im.pe
    k = 0
    for dd in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        for i in dd.imports:
            n = (i.name or b"?").decode()
            if n == "g_pMemAlloc":
                continue
            a = MINE + k * 8
            k += 1
            u.mem_write(i.address, struct.pack("<Q", a))
            mine[a] = dd.dll.decode() + "!" + n
    u.hook_add(UC_HOOK_CODE, stub, begin=MINE, end=MINE + 0x10000)
    _ = by_name

    schema = json.load(open(SCHEMA))
    classes = {c["name"]: c for l in schema["libs"] for c in l["classes"]}
    enums = {e["name"]: e for l in schema["libs"] for e in l["enums"]}
    read = lambda p, n: bytes(u.mem_read(p, n))  # noqa: E731

    def kv3(p):
        h, v = struct.unpack("<QQ", read(p, 16))
        t, sub = (h >> 2) & 0xf, (h >> 10) & 0xff
        if t == 1:
            return {"t": "null"}
        if t == 2:
            return {"t": "bool", "v": bool(v & 0xff), "sub": sub}
        if t == 3:
            return {"t": "int", "v": struct.unpack("<q", struct.pack("<Q", v))[0], "sub": sub}
        if t == 4:
            return {"t": "uint", "v": v, "sub": sub}
        if t == 5:
            return {"t": "double", "v": struct.unpack("<d", struct.pack("<Q", v))[0], "sub": sub}
        if t == 6:
            bt = (h >> 2) & 0xff
            s = read(v, 512) if bt in (6, 0x26) else read(p + 8, 8) if bt == 0x16 else b""
            return {"t": "string", "v": s.split(b"\0", 1)[0].decode("utf-8", "replace"), "sub": sub}
        return {"t": "raw", "h": hex(h), "v": hex(v)}

    def attribute(mem, off):
        typ, = struct.unpack_from("<i", mem, off + 0xc)
        mode = mem[off + 0x18]
        n, = struct.unpack_from("<i", mem, off + 0x28)
        p, = struct.unpack_from("<Q", mem, off + 0x30)
        comps = []
        for i in range(max(n, 0)):
            c = kv3(p + i * 0x18)
            c["kind"] = read(p + i * 0x18 + 0x10, 1)[0]
            comps.append(c)
        res, = struct.unpack_from("<Q", mem, off + 0x10)
        vv = mem[off + 8]
        return {"type": typ, "mode": mode, "comps": comps, "resource": res != 0, "variableValue": vv == 1,
                "vtable": hex(struct.unpack_from("<Q", mem, off)[0])}

    dec = sd.Decoder(classes, enums, read)
    base_value = dec.value

    def value(mem, off, t):
        if t.startswith("CSmartPropAttribute") or t == "CSmartPropVariableValue":
            return attribute(mem, off)
        return base_value(mem, off, t)
    dec.value = value

    res = {}
    for name, c in sorted(classes.items()):
        fn = next((int(m["value"]["q"], 16) for m in c["metadata"]
                   if m["name"] == "MGetKV3ClassDefaults" and isinstance(m["value"], dict) and "q" in m["value"]), None)
        if fn is None:
            continue
        mem, err = d.run(fn, c["size"])
        if mem is None:
            res[name] = {"error": err}
            continue
        res[name] = dec.obj(mem, 0, name)
    json.dump({"unknown_imports": sorted(unknown), "classes": res}, open(out, "w"), indent=1)
    print(out, len(res), "classes;", sum(1 for v in res.values() if "error" in v), "errors; imports", sorted(unknown))


if __name__ == "__main__":
    main(sys.argv[1])

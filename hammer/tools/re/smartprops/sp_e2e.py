"""sp_e2e.py -- whole evaluations of real base vsmarts by smartprops.dll 20261124 itself (sp_world.py), the reference
for web/src/lib/smartprops/sp-e2e.test.ts.

    python sp_e2e.py <cases.json> <out.json>

cases.json: {"vsmart_dir": "...", "cases": [{"vsmart": "smartprops/x.vsmart", "transform": [px,py,pz,s, qx,qy,qz,qw],
             "tint": 4294967295, "editor": true, "trace": {...} | null, "configuration": [...]}]}

Every vsmart is created by the dll's slot 13 (0x18001f6b0) from the KV3 tier0's LoadKV3 reads out of the compiled
file's DATA block; the vsmarts it references are created first and handed out by a Python resource system
(DAT_180166510: vf 0x198 has-resource, vf 0x278 handle; a handle is {+0 the CSmartProp, +0x20 refcount}).
Each case runs slot 17 (0x18001f960) with a Python environment (vf0 Trace answers from the case's plane, vf1 the
case's experimental flag) and reads back the output parts, models, configuration, locators and handles.
"""
import hashlib
import json
import os
import re
import struct
import sys

from sp_world import World, Unhandled, UC_X86_REG_RAX, TIER0
from unicorn import UC_HOOK_CODE

SLOT13, SLOT17 = 0x18001f6b0, 0x18001f960
KV3_INIT, CBS_SET_RESOURCE = 0x18009e540, 0x18008edc0
KV3ID_SMARTPROP2 = 0x180123420
# the smartprop2 format GUID (0x180123428, 4dddb66e-c6ed-4bd0-a4ef-afb45a02acc2)
KV3ID_SMARTPROP2_GUID = bytes.fromhex("6eb6dd4dedc6d04ba4efafb45a02acc2")
SCHEMA_SYSTEM, RESOURCE_SYSTEM, RESOURCE_RELEASE = 0x180166500, 0x180166510, 0x180166518
CUTLBUFFER_CTOR = "??0CUtlBuffer@@QEAA@PEBXHW4BufferFlags_t@0@@Z"
LOADKV3 = "?LoadKV3@@YA_NPEAVKeyValues3@@PEAVCUtlString@@PEAVCUtlBuffer@@AEBUKV3ID_t@@PEBDI@Z"
READ_ONLY = 8


def data_block(path):
    b = open(path, "rb").read()
    _size, _hv, _rv, bo, bc = struct.unpack_from("<IHHII", b, 0)
    for i in range(bc):
        o = 8 + bo + i * 12
        cc, off, sz = struct.unpack_from("<4sII", b, o)
        if cc == b"DATA":
            return b[o + 4 + off:o + 4 + off + sz]
    raise ValueError("no DATA block in " + path)


class Runner:
    def __init__(self, vsmart_dir):
        self.dir = vsmart_dir
        w = self.w = World()
        w.init()
        self.props = {}       # fixed-up name -> CSmartProp*
        self.texts = {}       # synthetic cases: name -> KV3 text (loaded by tier0's text reader in place of a file)
        self.loaded_kv = {}   # name -> the KeyValues3 tier0 made of it (dumped for the test)
        self.handles = {}     # fixed-up name -> handle
        self._schema()
        self._resources()
        w.w64(RESOURCE_RELEASE, 0)

    # -- the schema system: FindTypeScopeForModule (vf 0x68) / FindDeclaredClass (scope vf 0x10) ------------------
    def _schema(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        from schema_dump import Image, binding_records
        im = Image(os.path.join(os.path.dirname(__import__("sp_world").SP_DLL), "smartprops_20261124.dll"))
        _, recs = binding_records(im)
        w = self.w
        self.class_rec = {w.cstr(w.q(r + 8)): r for r in recs}
        # Each class record's +0 (m_pSelf) is written by schemasystem when the module installs its bindings; nothing in
        # the dll writes it. The IsA test 0x18008f0f0 compares an object's binding (vf 0, reads its class record's +0)
        # with a class record's +0 and walks +0x29 / +0x38 (base classes) from there, so a null +0 makes every IsA
        # false (no criterion ever found). Pointing +0 at the record itself gives the identity the engine has.
        for r in recs:
            if w.q(r) == 0:
                w.w64(r, r)

        def find_class(w):
            out, name = w.arg(1), w.cstr(w.arg(2))
            w.w64(out, self.class_rec.get(name, 0))
            w.u.reg_write(UC_X86_REG_RAX, out)
        scope = w.obj("TypeScope", {2: find_class})
        sysobj = w.obj("SchemaSystem", {13: lambda w: w.u.reg_write(UC_X86_REG_RAX, scope)})
        w.w64(SCHEMA_SYSTEM, sysobj)

    def _resources(self):
        w = self.w

        def key(w):
            return w.bufstr(w.arg(1))

        def has(w):
            w.u.reg_write(UC_X86_REG_RAX, 1 if key(w) in self.handles else 0)

        def handle(w):
            w.u.reg_write(UC_X86_REG_RAX, self.handles.get(key(w), 0))
        nop = lambda w: w.u.reg_write(UC_X86_REG_RAX, 0)  # noqa: E731  (load requests: nothing more can load here)
        def material(w):
            # vf 0xe8 (handle, 'vmat'): the case's material behind a handle the trace gave (Runner.material_handle)
            assert w.arg(2) == 0x74616d76, hex(w.arg(2))
            w.u.reg_write(UC_X86_REG_RAX, self.bindings.get(w.arg(1), 0))
        self.bindings = {}
        w.w64(RESOURCE_SYSTEM, w.obj("ResourceSystem", {0x198 // 8: has, 0x278 // 8: handle, 0xb0 // 8: nop, 0xd8 // 8: nop, 200 // 8: nop,
                                                        0xe8 // 8: material}))

    def material_handle(self, name, mats):
        """A handle for the material `name` (a fresh pointer); its binding {+0 IMaterial2, +0x20 loaded count} when the
        case lists it: vf 0x60 (&CUtlString, hash) the string attribute, vf 0x50 (&int, hash) -> bool the int attribute
        (sp-e2e.test.ts answers the same tables)."""
        w = self.w
        h = w.alloc(0x10)
        m = mats.get(name)
        if m is None:
            return h

        def string_attr(w):
            v = m.get("strings", {}).get(str(w.arg(2)))
            if v is not None:
                w.w64(w.arg(1), w.alloc(len(v.encode()) + 1, v.encode() + b"\0"))
            w.u.reg_write(UC_X86_REG_RAX, 1 if v is not None else 0)

        def int_attr(w):
            v = m.get("ints", {}).get(str(w.arg(2)))
            if v is not None:
                w.w32(w.arg(1), v)
            w.u.reg_write(UC_X86_REG_RAX, 1 if v is not None else 0)
        mat = w.obj("Material", {0x60 // 8: string_attr, 0x50 // 8: int_attr})
        b = w.alloc(0x28)
        w.w64(b, mat)
        w.w32(b + 0x20, 1 if m.get("loaded", True) else 0)
        self.bindings[h] = b
        return h

    # -- creating definitions -------------------------------------------------------------------------------------
    def bufstr_resource(self, name):
        w = self.w
        cbs = w.alloc(0xe0)
        w.w32(cbs + 4, 0xc00000c8)
        w.call(CBS_SET_RESOURCE, cbs, w.string(name))
        return cbs

    def references(self, rel):
        # m_sSmartProp is a plain string or {"@resource_name": ...} in the decoded files
        text = json.dumps(json.load(open(os.path.join(self.dir, rel + ".json"))))
        names = re.findall(r'"m_sSmartProp":\s*(?:\{\s*"@resource_name":\s*)?"([^"]*)"', text)
        return sorted(set(m.lower().replace("\\", "/") for m in names))

    def find(self, rel):
        for sub in ("csgo", "core"):
            p = os.path.join(self.dir, sub, rel + "_c")
            if os.path.exists(p):
                return p
        return None

    def load(self, rel, stack=()):
        rel = rel.lower()
        if rel in self.props:
            return self.props[rel]
        w = self.w
        if rel in self.texts:
            # a synthetic case: tier0's LoadKV3 reads the text (its header names the smartprop2 format)
            text = self.texts[rel].encode()
            blob = b"\0\0\0\0" + KV3ID_SMARTPROP2_GUID
            data = w.alloc(len(text) + 1, text + b"\0")
            buf = w.alloc(0x100)
            w.call(w.t0_exports[CUTLBUFFER_CTOR], buf, data, len(text), READ_ONLY)
        else:
            path = self.find(rel)
            if path is None:
                return 0
            for dep in self.references(os.path.relpath(path, self.dir)[:-2]):
                if dep != rel and dep not in stack and dep.endswith(".vsmart"):
                    self.load(dep, stack + (rel,))
            blob = data_block(path)
            data = w.alloc(len(blob), blob)
            buf = w.alloc(0x100)
            w.call(w.t0_exports[CUTLBUFFER_CTOR], buf, data, len(blob), READ_ONLY)
        kv = w.alloc(0x10)
        w.call(KV3_INIT, kv, 1, 8)
        err = w.alloc(0x10)
        # the format asked for is the file's own (the KV3 header's GUID; two base files carry an older one): the
        # resource system hands the type handler (0x180020080) the DATA block as it is
        fmt = w.alloc(0x18)
        w.w64(fmt, w.string("smartprop"))
        w.u.mem_write(fmt + 8, blob[4:20])
        ok = w.call(w.t0_exports[LOADKV3], kv, err, buf, fmt, w.string(rel), 0) & 0xff
        if not ok:
            raise Unhandled("LoadKV3 failed for %s: %s" % (rel, w.cstr(w.q(err))))
        if rel in self.texts:
            self.loaded_kv[rel] = self.kv3(kv)
        prop = w.call(SLOT13, 0, self.bufstr_resource(rel), kv, 0)
        self.props[rel] = prop
        h = w.alloc(0x40)
        w.w64(h, prop)
        w.w32(h + 0x20, 1)
        self.handles[rel] = h
        return prop

    # -- evaluating ---------------------------------------------------------------------------------------------
    def env(self, case):
        """ISmartPropEvaluationEnvironment: vf0 Trace(ray, hit) -> bool, vf1 the experimental-node gate."""
        w = self.w
        plane = case.get("trace")

        def trace(w):
            ray, hit = w.arg(1), w.arg(2)
            start, d, length = w.f32(ray, 3), w.f32(ray + 0xc, 3), w.f32(ray + 0x18)
            flags = w.d(ray + 0x1c)
            self.rays.append([start, d, length, flags])
            if not plane:
                w.u.reg_write(UC_X86_REG_RAX, 0)
                return
            # a horizontal plane z = h (hit when the ray crosses it within its length)
            h = plane["z"]
            if d[2] == 0 or (h - start[2]) / d[2] < 0 or (h - start[2]) / d[2] > length:
                w.u.reg_write(UC_X86_REG_RAX, 0)
                return
            t = (h - start[2]) / d[2]
            pos = [start[0] + d[0] * t, start[1] + d[1] * t, h]
            w.u.mem_write(hit, struct.pack("<6f", *pos, *plane.get("normal", [0, 0, 1])))
            w.w64(hit + 0x18, self.material_handle(plane["material"], case.get("materials", {})) if plane.get("material") else 0)
            self.hits.append(pos)
            w.u.reg_write(UC_X86_REG_RAX, 1)
        editor = 1 if case.get("editor", True) else 0
        return w.obj("Env", {0: trace, 1: lambda w: w.u.reg_write(UC_X86_REG_RAX, editor)})

    def named(self, entries):
        """Argument 8: CUtlVector of 0x40-byte entries (+0 name char*, +0x10 transform, +0x30 shape), or 0."""
        if not entries:
            return 0
        w = self.w
        data = w.alloc(0x40 * len(entries))
        for k, e in enumerate(entries):
            at = data + 0x40 * k
            w.w64(at, w.alloc(len(e["name"]) + 1, e["name"].encode() + b"\0"))
            w.u.mem_write(at + 0x10, struct.pack("<8I", *e["transform"]))
            w.w64(at + 0x30, self.mesh_shape(e["mesh"]) if e.get("mesh") is not None else 0)
        v = w.alloc(0x18)
        w.w32(v, len(entries))
        w.w64(v + 8, data)
        return v

    def mesh_shape(self, m):
        """ISmartPropShapeMesh answered from the case (sp-mesh-mock.ts reads the same tables): vf 0x8 1, vf 0x18 valid,
        vf 0x10 faces, vf 0x20 vertex counts, vf 0x28 open edges [invert * 2 + shared], vf 0x30 material faces
        [invert], vf 0x38 / 0x40 / 0x50 frames (12 matrix floats, u, v; bits), vf 0x48 the edges whose angle is in
        [min, max] (or not, inverted), appended; vf 0x58 leaves its list empty."""
        w = self.w

        def put_list(out, items):
            n0, p0 = w.i32(out), w.q(out + 8)
            old = [w.i32(p0 + 4 * i) for i in range(n0)] if n0 else []
            allv = old + list(items)
            if not allv:
                return
            buf = w.alloc(4 * len(allv), struct.pack("<%di" % len(allv), *allv))
            w.w32(out, len(allv))
            w.w64(out + 8, buf)
            w.w32(out + 0x10, len(allv))
            w.w32(out + 0x14, 0)

        def put_frame(fr, mat, pu, pv):
            w.u.mem_write(mat, struct.pack("<12I", *fr[:12]))
            w.w32(pu, fr[12])
            w.w32(pv, fr[13])

        def rax(v):
            w.u.reg_write(UC_X86_REG_RAX, v & 0xffffffffffffffff)

        def open_edges(w):
            face, inv, sh = w.arg(1) & 0xffffffff, w.arg(2) & 0xff, w.arg(3) & 0xff
            rax(m["openEdges"][str(face)][(1 if inv else 0) * 2 + (1 if sh else 0)])

        def materials(w):
            name, inv, out = w.cstr(w.arg(1)), w.arg(2) & 0xff, w.arg(3)
            put_list(out, m.get("materials", {}).get(name, [[], []])[1 if inv else 0])

        def edges(w):
            lo, hi = struct.unpack("<2f", struct.pack("<2I", w.xmm_bits(1), w.xmm_bits(2)))
            inv, out = w.arg(3) & 0xff, w.arg(4)
            put_list(out, [int(e) for e, a in m.get("edgeAngles", {}).items()
                           if (lo <= struct.unpack("<f", struct.pack("<I", a))[0] <= hi) != bool(inv)])

        slots = {
            1: lambda w: rax(1),
            2: lambda w: put_list(w.arg(1), m["faces"]),
            3: lambda w: rax(1 if m["valid"] else 0),
            4: lambda w: rax(m["vertexCount"][str(w.arg(1) & 0xffffffff)]),
            5: open_edges,
            6: materials,
            7: lambda w: put_frame(m["frames"][str(w.arg(1) & 0xffffffff)][str(w.arg(2) & 0xffffffff)], w.arg(3), w.arg(4), w.arg(5)),
            8: lambda w: put_frame(m["frames"][str(w.arg(1) & 0xffffffff)]["t" if w.arg(2) & 0xff else "f"], w.arg(3), w.arg(4), w.arg(5)),
            9: edges,
            10: lambda w: put_frame(m["edgeFrames"][str(w.arg(1) & 0xffffffff)], w.arg(2), w.arg(3), w.arg(4)),
            11: lambda w: None,
        }
        return w.obj("MeshShape", slots)

    def vec(self, at, stride):
        w = self.w
        n, p = w.i32(at), w.q(at + 8)
        return [p + i * stride for i in range(n)]

    def kv3(self, p):
        """A KV3 value as [type, subtype, value] (header bits 2..5 type, 10..17 subtype; strings inline when the low
        byte of the header's type field is 0x16, else through the pointer at +8; tables: hashes[cap], values[cap]
        (8-aligned), names[cap] from +0x18 or through it when +0x15 is set, count at +0x10)."""
        w = self.w
        h, v = w.q(p), w.q(p + 8)
        t, sub = (h >> 2) & 0xf, (h >> 10) & 0xff
        if t == 1:
            return [t, sub, None]
        if t == 2:
            return [t, sub, bool(v & 0xff)]
        if t in (3, 4):
            return [t, sub, struct.unpack("<q" if t == 3 else "<Q", struct.pack("<Q", v))[0]]
        if t == 5:
            return [t, sub, "%016x" % v]
        if t == 6:
            bt = (h >> 2) & 0xff
            return [t, sub, w.cstr(p + 8) if bt == 0x16 else (w.cstr(v) if v else "")]
        if t == 8:
            # array: +4 capacity, +8 count, +0xd set when the element pointers live at *(+0x10), else inline from +0x10
            cnt = w.i32(v + 8)
            d = w.q(v + 0x10) if w.u.mem_read(v + 0xd, 1)[0] else v + 0x10
            return [t, sub, [self.kv3(w.q(d + 8 * i)) for i in range(cnt)]]
        if t == 9:
            cnt, cap = w.i32(v + 0x10), w.i32(v + 4)
            d = w.q(v + 0x18) if w.u.mem_read(v + 0x15, 1)[0] else v + 0x18
            a8 = (cap * 4 + 7) & ~7
            return [t, sub, {w.cstr(w.q(d + a8 + cap * 8 + 8 * i)): self.kv3(w.q(d + a8 + 8 * i)) for i in range(cnt)}]
        raise Unhandled("KV3 type %d in an output" % t)

    def path(self, at):
        w = self.w
        n = w.i32(at)
        ids = [w.i32(at + 4 + 4 * i) for i in range(min(n, 7))]
        ids += [w.i32(p) for p in self.vec(at + 0x20, 4)]
        return ids

    def _watch_seeds(self):
        """CUniformRandomStream's default constructor (tier0 0x18015e900) seeds from the clock (GenerateDefaultRandomSeed's
        formula); the evaluation context's master stream (+0x194, 0x18000d4b0) keeps that seed. Record each seed the
        constructor writes (at 0x18015e9b5: mov [rbx], ecx) by stream address."""
        if getattr(self, "seeds", None) is not None:
            return
        self.seeds = []
        from unicorn.x86_const import UC_X86_REG_RBX, UC_X86_REG_ECX
        def h(uc, a, sz, _):
            self.seeds.append((uc.reg_read(UC_X86_REG_RBX), uc.reg_read(UC_X86_REG_ECX)))
        self.w.u.hook_add(UC_HOOK_CODE, h, begin=TIER0 + 0x15e9b5, end=TIER0 + 0x15e9b5)

    def evaluate(self, case):
        w = self.w
        self._watch_seeds()
        self.seeds.clear()
        prop = self.load(case["vsmart"])
        if not prop:
            raise Unhandled("no such vsmart " + case["vsmart"])
        self.rays, self.hits = [], []
        xf = w.alloc(0x20, struct.pack("<8f", *case.get("transform", [0, 0, 0, 1, 0, 0, 0, 1])))
        tint = w.alloc(4, struct.pack("<I", case.get("tint", 0xffffffff)))
        sink = w.alloc(0x200)
        cfg_out = w.alloc(0x20)
        locs, handles = w.alloc(0x20), w.alloc(0x20)
        named = self.named(case.get("named", []))
        w.call(SLOT17, 0, self.env(case), prop, xf, tint, 0, 0, named, 0, 0, cfg_out, locs, handles, sink)
        models = [w.bufstr(m) for m in self.vec(sink + 0xb8, 0xe0)]
        parts = []
        for p in self.vec(sink + 0xa0, 0xa0):
            # [path, transform bits (position, scale, rotation), model scale bits, tint, model, material-override set,
            #  material-tint set (+0x90, context +0x168), deformer (+0x94, context +0x15c), deform mode, attributes]
            parts.append([self.path(p), [w.d(p + 0x40 + 4 * k) for k in range(8)], [w.d(p + 0x60 + 4 * k) for k in range(3)],
                          w.d(p + 0x6c), w.i32(p + 0x88), w.i32(p + 0x8c), w.i32(p + 0x90), w.i32(p + 0x94),
                          w.i32(p + 0x98), self.kv3(p + 0x70)])
        # the master stream: the constructed stream 0x128 bytes after another (+0x6c, +0x194); its seed as the
        # constructor leaves it (idum = -|seed|)
        addrs = {a for a, _ in self.seeds}
        master = [struct.unpack("<i", struct.pack("<I", v & 0xffffffff))[0] for a, v in self.seeds if a - 0x128 in addrs]
        handles = [[self.path(h), [w.d(h + 0x40 + 4 * k) for k in range(8)], w.d(h + 0x60), w.u.mem_read(h + 0x64, 1)[0],
                    w.i32(h + 0x68)] for h in self.vec(handles, 0x70)]
        # configuration entries (0x60): path, seed +0x38, choice +0x3c, locator deltas (count +0x48, 0x60 each: name
        # CUtlString +0, transform +0x10, min +0x30, max +0x3c, angle +0x48, +0x50 / +0x54 raw)
        def delta(d):
            np = w.q(d)
            return [w.cstr(np) if np else "", [w.d(d + 0x10 + 4 * k) for k in range(8)], [w.d(d + 0x30 + 4 * k) for k in range(3)],
                    [w.d(d + 0x3c + 4 * k) for k in range(3)], w.d(d + 0x48), w.d(d + 0x50), w.d(d + 0x54)]
        # +0x40: the byte 0x18000f4f0 sets (0x180094810(1)) on every entry the evaluation read, 0 after the load
        config = [[self.path(e), w.i32(e + 0x38), w.i32(e + 0x3c), [delta(d) for d in self.vec(e + 0x48, 0x60)],
                   w.u.mem_read(e + 0x40, 1)[0]]
                  for e in self.vec(cfg_out, 0x60)]
        # locator records (0xd0): path, name (CBufferString +0x38), kind +0x60, flags +0x64, transform +0x70, then
        # +0x90 .. +0xcc as raw dwords
        locators = [[self.path(r), w.bufstr(r + 0x38), w.i32(r + 0x60), w.i32(r + 0x64), [w.d(r + 0x70 + 4 * k) for k in range(8)],
                     [w.d(r + 0x90 + 4 * k) for k in range(16)]] for r in self.vec(locs, 0xd0)]
        # material override sets (+0xe8, 0x28 each, the map at +8) and tint sets (+0x100, 0x20 each, the map at +0):
        # CUtlHashtable<int, int> (+4 allocation count, +8 entries, +0x10 count, +0x14 capacity; entries 0xc: hash
        # word (negative: empty), key, value), as [key, value] pairs sorted by key
        def table(m):
            cap, ents = w.i32(m + 0x14), (w.q(m + 8) if w.i32(m + 4) & 0x7fffffff else 0)
            pairs = [[w.i32(ents + 0xc * i + 4), w.i32(ents + 0xc * i + 8)] for i in range(cap) if ents and w.i32(ents + 0xc * i) >= 0]
            return sorted(pairs)
        overrides = [table(s + 8) for s in self.vec(sink + 0xe8, 0x28)]
        tints = [[[k, v & 0xffffffff] for k, v in table(s)] for s in self.vec(sink + 0x100, 0x20)]
        # deformers (+0xd0, 0x80 each, 0x180093780 / 0x1800942f0): transform +0, size +0x20, counts +0x2c, mode +0x38,
        # points CUtlVector<Vector> +0x40 (count, +8 data), handles +0x58, flip byte +0x70; floats as bits
        def fvec(at):
            n, p = w.i32(at), w.q(at + 8)
            return [w.d(p + 4 * k) for k in range(3 * n)]
        deformers = [[[w.d(r + 4 * k) for k in range(8)], [w.d(r + 0x20 + 4 * k) for k in range(3)],
                      [w.i32(r + 0x2c + 4 * k) for k in range(3)], w.i32(r + 0x38), fvec(r + 0x40), fvec(r + 0x58),
                      w.u.mem_read(r + 0x70, 1)[0]] for r in self.vec(sink + 0xd0, 0x80)]
        return {"models": models, "parts": parts, "rays": self.rays, "masterSeed": master[0] if master else None,
                "handles": handles, "config": config, "locators": locators, "overrideSets": overrides, "tintSets": tints,
                "deformers": deformers}


def f32bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bits_f32(b):
    return struct.unpack("<f", struct.pack("<I", b))[0]


LARGE = 300


def main(cases_path, out_path):
    spec = json.load(open(cases_path))
    r = Runner(spec.get("vsmart_dir") or os.environ.get("SP_VSMART_DIR"))
    results = []
    try:
        for case in spec["cases"]:
            if case.get("kv3_text"):
                r.texts[case["vsmart"].lower()] = case["kv3_text"]
            c = dict(case)
            c["transform"] = [bits_f32(b) for b in case["transform"]]
            try:
                res = r.evaluate(c)
            except Unhandled as ex:
                res = {"error": str(ex)}
            res.pop("rays", None)
            if case.get("kv3_text"):
                res["kv3"] = r.loaded_kv.get(case["vsmart"].lower())
            if len(res.get("parts", [])) > LARGE:
                # a large output is kept as the SHA-256 of its canonical JSON (sp-e2e.test.ts hashes its own the same
                # way) plus its first parts, to keep the vectors file small
                parts = res.pop("parts")
                res["partsCount"] = len(parts)
                res["partsSha256"] = hashlib.sha256(json.dumps(parts, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
                res["partsHead"] = parts[:LARGE]
            results.append(res)
            print(case["vsmart"], len(res.get("parts", [])), res.get("error", ""), flush=True)
    finally:
        r.w.math.close()
    json.dump({"results": results}, open(out_path, "w"), separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

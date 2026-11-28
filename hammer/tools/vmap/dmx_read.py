"""dmx_read.py -- reader for Valve binary DMX (encoding "binary" version 9), as written by Hammer for .vmap.

Usage:
    python tools/vmap/dmx_read.py <file.vmap>                  # summary: header, counts, first elements
    python tools/vmap/dmx_read.py --schema <dir> <out.json>    # walk a tree of .vmap files, collect
                                                               # per-element-type attribute names/types/versions
    from dmx_read import parse; hdr, prefix, strings, elements = parse(open(p,'rb').read())

Layout (see docs/re/DOCUMENT.md section 3):
    header cstring  "<!-- dmx encoding binary 9 format vmap 40 -->\\n" + NUL
    int32 nPrefix; per prefix element: int32 nAttr, attrs {cstring name, u8 type, value (strings inline)}
    int32 nStrings, nStrings cstrings                          (string table)
    int32 nElements; per element: int32 typeStr, int32 nameStr, 16-byte GUID
    per element: int32 nAttr; attrs {int32 nameStr, u8 type, value}
      string = int32 string-table index; binary = int32 len + bytes; element = int32 index
      (-1 null, -2 followed by a GUID cstring); arrays = int32 count + values (string arrays inline cstrings)
    Type ids: 1 element 2 int 3 float 4 bool 5 string 6 binary 7 time 8 color 9 vector2 10 vector3
      11 vector4 12 qangle 13 quaternion 14 matrix 15 uint64 16 uint8; arrays = base + 0x20
      (matches hammer.dll 20261112: 'children' registered with type 0x21).

Verified: parses all 330 binary .vmap files under content/csgo* (formats 35, 37, 40) with every byte
consumed (assert at end). Text (keyvalues2) files are skipped. Read-only.

Elements are returned as [type, name, guid_bytes, [(attrName, typeId, value), ...]]; element values are
('E', index); fixed-size scalars are raw bytes.
"""
import sys, os, struct, json, collections

SZ = {2: 4, 3: 4, 4: 1, 7: 4, 8: 4, 9: 8, 10: 12, 11: 16, 12: 12, 13: 16, 14: 64, 15: 8, 16: 1}
NAMES = {1: 'element', 2: 'int', 3: 'float', 4: 'bool', 5: 'string', 6: 'binary', 7: 'time', 8: 'color',
         9: 'vector2', 10: 'vector3', 11: 'vector4', 12: 'qangle', 13: 'quaternion', 14: 'matrix',
         15: 'uint64', 16: 'uint8'}
ARR_BASE = 32


class _R:
    def __init__(s, b, o=0): s.b = b; s.o = o
    def i32(s): v = struct.unpack_from('<i', s.b, s.o)[0]; s.o += 4; return v
    def u8(s): v = s.b[s.o]; s.o += 1; return v
    def cstr(s):
        e = s.b.index(b'\0', s.o); v = s.b[s.o:e].decode('utf-8', 'replace'); s.o = e + 1; return v
    def raw(s, n): v = s.b[s.o:s.o + n]; s.o += n; return v


def tname(t):
    if t in NAMES: return NAMES[t]
    if t - ARR_BASE in NAMES: return NAMES[t - ARR_BASE] + '_array'
    return 'T%d' % t


def _val(r, t, strs, inline):
    if t > ARR_BASE:
        n = r.i32(); return [_val(r, t - ARR_BASE, strs, True) for _ in range(n)]
    if t == 1:
        i = r.i32()
        if i == -2: return ('E', -2, r.cstr())
        return ('E', i)
    if t == 5: return r.cstr() if inline else strs[r.i32()]
    if t == 6: n = r.i32(); return r.raw(n)
    if t in SZ: return r.raw(SZ[t])
    raise ValueError('unknown attribute type %d at 0x%x' % (t, r.o))


def parse(b):
    e = b.index(b'\0'); hdr = b[:e].decode(); r = _R(b, e + 1)
    prefix = []
    for _ in range(r.i32()):
        attrs = []
        for _ in range(r.i32()):
            nm = r.cstr(); t = r.u8(); attrs.append((nm, t, _val(r, t, None, True)))
        prefix.append(attrs)
    strs = [r.cstr() for _ in range(r.i32())]
    elems = []
    for _ in range(r.i32()):
        ty = strs[r.i32()]; nm = strs[r.i32()]; g = r.raw(16); elems.append([ty, nm, g, []])
    for el in elems:
        for _ in range(r.i32()):
            nm = strs[r.i32()]; t = r.u8(); el[3].append((nm, t, _val(r, t, strs, False)))
    assert r.o == len(b), (r.o, len(b))
    return hdr, prefix, strs, elems


def schema(root, out):
    sch = collections.defaultdict(dict); counts = collections.Counter(); ok = bad = 0
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if not f.endswith('.vmap'): continue
            p = os.path.join(dp, f)
            with open(p, 'rb') as fh: b = fh.read()
            if b'binary' not in b[:40]: continue
            try: hdr, pre, strs, elems = parse(b); ok += 1
            except Exception as ex: bad += 1; print('ERR', p, repr(ex)[:200], file=sys.stderr); continue
            fmt = hdr.split('format vmap ')[1].split()[0]
            for ty, nm, g, attrs in elems:
                counts[ty] += 1
                for an, t, v in attrs:
                    sch[ty].setdefault(an, {}).setdefault(tname(t), set()).add(fmt)
    res = {k: {'count': counts[k], 'attrs': {a: {t: sorted(f) for t, f in v.items()} for a, v in d.items()}}
           for k, d in sch.items()}
    json.dump(res, open(out, 'w'), indent=1)
    print('ok', ok, 'bad', bad)
    for k in sorted(res): print(k, counts[k], len(res[k]['attrs']))


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--schema':
        schema(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 2:
        hdr, pre, strs, els = parse(open(sys.argv[1], 'rb').read())
        print(hdr); print('prefix attrs:', [(a, tname(t)) for a, t, v in pre[0]] if pre else [])
        print('strings', len(strs), 'elements', len(els))
        for i, e in enumerate(els[:20]): print(i, e[0], repr(e[1]), [a for a, t, v in e[3]][:8])
    else:
        print(__doc__)

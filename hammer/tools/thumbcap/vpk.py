"""vpk.py <dir.vpk> <substring> [outdir]: list / extract entries whose path contains substring."""
import struct, sys, os
d = sys.argv[1]; sub = sys.argv[2].lower(); out = sys.argv[3] if len(sys.argv) > 3 else None
f = open(d, 'rb'); sig, ver, tree = struct.unpack('<III', f.read(12))
if ver == 2: f.read(16)
hdr = f.tell()
def cstr():
    b = bytearray()
    while (c := f.read(1)) != b'\0': b += c
    return b.decode('latin1')
while (ext := cstr()):
    while (path := cstr()):
        while (name := cstr()):
            crc, pre, arc, off, ln, term = struct.unpack('<IHHIIH', f.read(18))
            prel = f.read(pre)
            full = (path + '/' if path != ' ' else '') + name + '.' + ext
            if sub in full.lower():
                print(full, arc, ln)
                if out:
                    if arc == 0x7fff: data = prel + open(d, 'rb').read()[hdr + tree + off: hdr + tree + off + ln]
                    else:
                        a = open(d.replace('_dir.vpk', '_%03d.vpk' % arc), 'rb'); a.seek(off); data = prel + a.read(ln)
                    p = os.path.join(out, full); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)

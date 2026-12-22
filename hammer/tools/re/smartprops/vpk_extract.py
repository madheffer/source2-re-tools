"""Extract files of one extension from a Source 2 VPK (v2) directory + its chunk archives.

    python tools/re/smartprops/vpk_extract.py <pak01_dir.vpk> <ext> <out_dir>

Example: python tools/re/smartprops/vpk_extract.py ".../game/csgo/pak01_dir.vpk" vsmart_c tools/re/out/vsmart
Read-only on the game files; writes <out_dir>/<path>/<name>.<ext>.
"""
import os
import struct
import sys


def cstr(b, i):
    j = b.index(b"\0", i)
    return b[i:j].decode("utf-8", "replace"), j + 1


def main():
    dir_path, want, out = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(dir_path, "rb") as f:
        data = f.read()
    sig, ver, tree = struct.unpack_from("<III", data, 0)
    assert sig == 0x55AA1234 and ver == 2, (hex(sig), ver)
    hdr = 28
    i = hdr
    base = dir_path[:-len("_dir.vpk")]
    n = 0
    while True:
        ext, i = cstr(data, i)
        if not ext:
            break
        while True:
            path, i = cstr(data, i)
            if not path:
                break
            while True:
                name, i = cstr(data, i)
                if not name:
                    break
                crc, pre, arc, off, ln, term = struct.unpack_from("<IHHIIH", data, i)
                i += 18
                preload = data[i:i + pre]
                i += pre
                if ext != want:
                    continue
                if arc == 0x7FFF:
                    body = data[hdr + tree + off: hdr + tree + off + ln]
                else:
                    with open("%s_%03d.vpk" % (base, arc), "rb") as a:
                        a.seek(off)
                        body = a.read(ln)
                rel = (path.strip() + "/" if path.strip() else "") + name + "." + ext
                dst = os.path.join(out, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as w:
                    w.write(preload + body)
                n += 1
    print("extracted", n)


if __name__ == "__main__":
    main()

"""strwho.py <dll> <string>... -- where an exact string lives and who uses it: code (lea rip) and data (pointers)."""
import sys, struct, re, bisect, pefile

pe = pefile.PE(sys.argv[1], fast_load=True)
pe.parse_data_directories([pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]])
base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
starts = sorted(e.struct.BeginAddress for e in pe.DIRECTORY_ENTRY_EXCEPTION)
text = [s for s in pe.sections if s.Characteristics & 0x20000000]


def owner(r):
    i = bisect.bisect_right(starts, r) - 1
    return starts[i] if i >= 0 else 0


for want in sys.argv[2:]:
    needle = b"\0" + want.encode() + b"\0"
    p = img.find(needle)
    while p >= 0:
        at = p + 1
        print(f"'{want}' @ {base + at:x}")
        for s in text:
            lo = s.VirtualAddress; data = img[lo:lo + s.Misc_VirtualSize]
            for m in re.finditer(rb"[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", data):
                q = m.start()
                if lo + q + 7 + struct.unpack_from("<i", data, q + 3)[0] == at:
                    print(f"   code {base + lo + q:x} in fn {base + owner(lo + q):x}")
        ref = struct.pack("<Q", base + at)
        d = img.find(ref)
        while d >= 0:
            ctx = struct.unpack_from("<6Q", img, d - 16)
            print(f"   data {base + d:x}  ctx " + " ".join(f"{x:x}" for x in ctx))
            d = img.find(ref, d + 1)
        p = img.find(needle, p + 1)

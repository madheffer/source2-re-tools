import sys, struct, pefile
pe = pefile.PE(sys.argv[1]); b = pe.OPTIONAL_HEADER.ImageBase; img = pe.get_memory_mapped_image()
lo, hi = int(sys.argv[2],16), int(sys.argv[3],16)
text = [s for s in pe.sections if s.Name.startswith(b'.text')][0]
va = text.VirtualAddress; data = img[va:va + text.Misc_VirtualSize]
import bisect
ex=[(b+e.struct.BeginAddress,b+e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION]; ex.sort(); st=[e[0] for e in ex]
def owner(a):
    i=bisect.bisect_right(st,a)-1
    return ex[i][0] if i>=0 and a<ex[i][1] else 0
refs = {}
for i in range(len(data) - 7):
    if data[i] in (0x48, 0x4c) and data[i + 1] in (0x8d, 0x8b):
        tgt = b + va + i + 7 + struct.unpack('<i', data[i + 3:i + 7])[0]
        if lo<=tgt<hi: refs.setdefault(tgt, []).append(b + va + i)
a=lo
while a<hi:
    off=a-b; e=img.find(b'\0',off); s=img[off:e]
    if len(s)>=3 and all(32<=c<127 for c in s):
        print(hex(a), s.decode(), [(hex(r),hex(owner(r))) for r in refs.get(a,[])][:6])
        a=b+e+1
    else: a+=1

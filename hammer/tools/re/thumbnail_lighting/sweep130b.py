import sys, pefile, capstone, re
pe = pefile.PE(sys.argv[1]); base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
img = pe.get_memory_mapped_image()
seen=set()
for e in pe.DIRECTORY_ENTRY_EXCEPTION:
    s, t = e.struct.BeginAddress, e.struct.EndAddress
    if s in seen: continue
    seen.add(s)
    hits={}
    for i in md.disasm(img[s:t], base+s):
        m = re.match(r'(?:xmmword|dword|qword) ptr \[(r\w+) \+ (0x1[3-9a-b][0-9a-f])\], (?:xmm|e|r)', i.op_str)
        if m and m.group(1) not in ('rsp','rbp'):
            hits.setdefault(m.group(1), set()).add(int(m.group(2),16))
    for r,h in hits.items():
        if len([x for x in h if 0x130<=x<0x1c0])>=8 and 0x1b0 <= max(h):
            print(hex(base+s), r, sorted(hex(x) for x in h))

import sys, pefile, capstone, re
pe = pefile.PE(sys.argv[1]); base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
img = pe.get_memory_mapped_image()
rf = pe.DIRECTORY_ENTRY_EXCEPTION
seen=set()
for e in rf:
    s, t = e.struct.BeginAddress, e.struct.EndAddress
    if s in seen: continue
    seen.add(s)
    code = img[s:t]
    hits=set()
    for i in md.disasm(code, base+s):
        m = re.match(r'xmmword ptr \[(r\w+) \+ (0x1[3-9a-b]0)\], xmm', i.op_str)
        if m and i.mnemonic in ('movups','movaps','movdqu','movdqa'):
            hits.add(int(m.group(2),16))
    if {0x130,0x170,0x1b0} <= hits:
        print(hex(base+s), hex(base+t), sorted(hex(h) for h in hits))

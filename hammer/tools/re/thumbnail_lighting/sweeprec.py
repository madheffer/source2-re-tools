import sys, pefile, capstone, re
pe = pefile.PE(sys.argv[1]); base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
img = pe.get_memory_mapped_image(); seen=set()
for e in pe.DIRECTORY_ENTRY_EXCEPTION:
    s, t = e.struct.BeginAddress, e.struct.EndAddress
    if s in seen: continue
    seen.add(s); w={}
    for i in md.disasm(img[s:t], base+s):
        m = re.match(r'(dword|xmmword|qword) ptr \[(r\w+)(?: \+ (0x[0-9a-f]+))?\], ', i.op_str)
        if m and i.mnemonic.startswith('mov'):
            w.setdefault(m.group(2),set()).add(int(m.group(3) or '0',16))
    for reg,o in w.items():
        for b in o:
            if b+0x5c in o and b+0x7c in o and b+0x80 in o and b+0x60 in o and b+0x40 in o:
                print(hex(base+s), reg, hex(b)); break

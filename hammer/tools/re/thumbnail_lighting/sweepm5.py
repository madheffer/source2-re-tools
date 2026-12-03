import sys, pefile, capstone, re
pe = pefile.PE(sys.argv[1], fast_load=True); pe.parse_data_directories([3]); base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
img = pe.get_memory_mapped_image(); seen=set()
for e in pe.DIRECTORY_ENTRY_EXCEPTION:
    s, t = e.struct.BeginAddress, e.struct.EndAddress
    if s in seen: continue
    seen.add(s); w={}; cv=0; rd={}
    for i in md.disasm(img[s:t], base+s):
        if i.mnemonic in ('cvtsi2ss','cvtdq2ps'): cv+=1
        m = re.match(r'(?:dword|xmmword|qword) ptr \[(r\w+) \+ (0x[0-9a-f]+)\], ', i.op_str)
        if m and m.group(1) not in ('rsp','rbp','rip'): w.setdefault(m.group(1),set()).add(int(m.group(2),16))
        for m in re.finditer(r', (?:dword|qword|xmmword) ptr \[(r\w+) \+ (0x[0-9a-f]+)\]', i.op_str): rd.setdefault(m.group(1),set()).add(int(m.group(2),16))
    if cv>=3:
        for reg,o in w.items():
            if (0x1a0 in o or 0x1a4 in o) and (0x1b0 in o or 0x1b4 in o): print(hex(base+s), hex(base+t), reg, cv)

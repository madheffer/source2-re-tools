import sys, pefile, capstone, re
pe = pefile.PE(sys.argv[1], fast_load=True); pe.parse_data_directories([3]); base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
img = pe.get_memory_mapped_image(); seen=set()
offs = [int(x,16) for x in sys.argv[2].split(',')]
lo, hi = int(sys.argv[3],16), int(sys.argv[4],16)
for e in pe.DIRECTORY_ENTRY_EXCEPTION:
    s, t = e.struct.BeginAddress, e.struct.EndAddress
    if s in seen or not (lo <= base+s < hi): continue
    seen.add(s); w={}
    for i in md.disasm(img[s:t], base+s):
        for m in re.finditer(r'ptr \[(r\w+) \+ (0x[0-9a-f]+)\]', i.op_str):
            if m.group(1) not in ('rsp','rbp','rip'): w.setdefault(m.group(1),set()).add(int(m.group(2),16))
    for reg,o in w.items():
        if all(x in o for x in offs): print(hex(base+s), hex(base+t), reg)

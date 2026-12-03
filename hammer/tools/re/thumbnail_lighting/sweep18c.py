import sys, pefile, capstone, re
pe = pefile.PE(sys.argv[1]); base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
img = pe.get_memory_mapped_image(); seen=set()
for e in pe.DIRECTORY_ENTRY_EXCEPTION:
    s, t = e.struct.BeginAddress, e.struct.EndAddress
    if s in seen: continue
    seen.add(s); w={}; r={}
    for i in md.disasm(img[s:t], base+s):
        for m in re.finditer(r'ptr \[(r\w+) \+ (0x[0-9a-f]+)\]', i.op_str):
            reg, off = m.group(1), int(m.group(2),16)
            if i.op_str.startswith(m.group(0)) or i.op_str.split(',')[0].endswith(m.group(0)+']') or i.op_str.find(m.group(0)) < i.op_str.find(','):
                w.setdefault(reg,set()).add(off)
            else: r.setdefault(reg,set()).add(off)
    for reg in w:
        if {0x18c,0x1ac} <= w[reg] or ({0x130,0x1b0}<=w[reg] and {0xd0,0xdc} <= r.get(reg,set())|w[reg]):
            print(hex(base+s), reg, sorted(hex(x) for x in w[reg] if 0x100<=x<0x1c0))

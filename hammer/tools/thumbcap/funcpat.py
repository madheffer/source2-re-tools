import sys,pefile,capstone,re
pe=pefile.PE(sys.argv[1]); b=pe.OPTIONAL_HEADER.ImageBase
ex=sorted((b+e.struct.BeginAddress,b+e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION)
t=[s for s in pe.sections if s.Name.startswith(b'.text')][0]; data=t.get_data(); va=b+t.VirtualAddress
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
pats=[re.compile(p) for p in sys.argv[2:]]
for s,e in ex:
    if not (va<=s<va+len(data)): continue
    txt='\n'.join(i.mnemonic+' '+i.op_str for i in md.disasm(data[s-va:e-va],s))
    if all(p.search(txt) for p in pats): print(hex(s),hex(e-s))

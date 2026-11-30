import sys,pefile,capstone,bisect
pe=pefile.PE(sys.argv[1]); b=pe.OPTIONAL_HEADER.ImageBase
ex=sorted((b+e.struct.BeginAddress,b+e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION); st=[e[0] for e in ex]
t=[s for s in pe.sections if s.Name.startswith(b'.text')][0]
data=t.get_data(); va=b+t.VirtualAddress
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
pats=sys.argv[2:]
for s,e in ex:
    if not (va<=s<va+len(data)): continue
    for i in md.disasm(data[s-va:e-va],s):
        txt=i.mnemonic+' '+i.op_str
        for p in pats:
            if p in txt: print(hex(s),hex(i.address),txt)

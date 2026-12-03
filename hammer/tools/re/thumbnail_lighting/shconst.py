import pefile,struct,capstone,re,sys
pe=pefile.PE(sys.argv[1],fast_load=True); pe.parse_data_directories([3])
img=pe.get_memory_mapped_image(); base=pe.OPTIONAL_HEADER.ImageBase
targets={0.2125:'lr',0.7154:'lg',0.0721:'lb',0.2126:'lr2',0.7152:'lg2',0.0722:'lb2',0.299:'r601',0.587:'g601'}
import array
rd=[s for s in pe.sections if s.Name.startswith(b'.rdata')][0]
lo=rd.VirtualAddress; hi=lo+rd.Misc_VirtualSize
found={}
fl=struct.unpack_from('<%df'%((hi-lo)//4),img,lo)
for k,v in enumerate(fl):
    for t,n in targets.items():
        if abs(v-t)<2e-6: found.setdefault(n,[]).append(lo+4*k)
print({n:len(l) for n,l in found.items()})
addrs={base+o:n for n,l in found.items() for o in l}
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
seen=set(); hits={}
for e in pe.DIRECTORY_ENTRY_EXCEPTION:
    s,t=e.struct.BeginAddress,e.struct.EndAddress
    if s in seen: continue
    seen.add(s)
    code=img[s:t]
    for i in md.disasm(code,base+s):
        m=re.search(r'\[rip \+ (0x[0-9a-f]+)\]',i.op_str)
        if m:
            a=i.address+i.size+int(m.group(1),16)
            if a in addrs: hits.setdefault(hex(base+s),set()).add(addrs[a])
for f,n in hits.items():
    if len(n)>=2: print(f,sorted(n))

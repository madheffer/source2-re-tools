import sys,pefile,capstone
pe=pefile.PE(sys.argv[1]); b=pe.OPTIONAL_HEADER.ImageBase
t=[s for s in pe.sections if s.Name.startswith(b'.text')][0]; data=t.get_data(); va=b+t.VirtualAddress
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64); md.detail=True
tg=int(sys.argv[2],16)
import struct
for i in range(len(data)-7):
    for L in (7,8,10,11):
        pass
# brute: find disp32 such that ip_next+disp == tg for common lengths
for off in range(len(data)-4):
    d=struct.unpack_from('<i',data,off)[0]
    for after in (0,1,4):
        if va+off+4+after+d==tg:
            for st in range(off-3,off-1):
                ins=list(md.disasm(data[st:st+16],va+st,1))
                if ins and ins[0].address+ins[0].size==va+off+4+after:
                    print(hex(ins[0].address),ins[0].mnemonic,ins[0].op_str)

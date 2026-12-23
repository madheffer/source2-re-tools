"""Writes web/src/data/particle_attribute_writes.json: vf 0xf0 (the particle attributes a function writes) of every
operator class of particles.dll, read from its code: a constant mask, or a mask and the attribute one field names (the
field from the class' schema). A class it cannot read that way is printed; those are ported by hand in
web/src/features/particle-sim/attribute-writes.ts.

    python tools/re/particles/attribute_writes.py [particles.dll]
"""
import json, os, re, struct, sys
import capstone, pefile
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..')
DATA=os.path.join(ROOT,'web','src','data')
DLL=sys.argv[1] if len(sys.argv)>1 else os.path.join(ROOT,'tools','re','binaries','particles_20261124.dll')
pe=pefile.PE(DLL,fast_load=True); base=pe.OPTIONAL_HEADER.ImageBase; img=pe.get_memory_mapped_image()
S=json.load(open(os.path.join(DATA,'particle_schema.json'),encoding='utf8'))['classes']
SLOT=0xf0
tds={}
for m in re.finditer(rb'\.\?AV(C_(?:OP|INIT)_\w+)@@\x00',img): tds[m.start()-0x10]=m.group(1).decode()
fn={}
for i in range(0,len(img)-24,4):
    if img[i:i+4]==b'\x01\0\0\0':
        sig,off,cd,td,chd,self=struct.unpack_from('<6I',img,i)
        if self==i and td in tds and off==0:
            j=img.find(struct.pack('<Q',base+i))
            if j!=-1: fn[tds[td]]=struct.unpack_from('<Q',img,j+8+SLOT)[0]
memo={}
def offs(n):
    if n in memo: return memo[n]
    r=set(); k=b'\0'+n.encode()+b'\0'; i=img.find(k)
    while i!=-1:
        p=struct.pack('<Q',base+i+1); j=img.find(p)
        while j!=-1: r.add(struct.unpack_from('<I',img,j+16)[0]); j=img.find(p,j+1)
        i=img.find(k,i+1)
    memo[n]=r; return r
def fields(c):
    out=[]
    while c and c in S: out+=[(x[0],x[1]) for x in S[c].get('fields',[])]; c=S[c].get('base')
    return out
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
def dis(a):
    s=[]
    for i in md.disasm(img[a-base:a-base+600],a):
        s.append(i.mnemonic+' '+i.op_str)
        if i.mnemonic=='ret': break
    return s
ONE=re.compile(r'mov ecx, dword ptr \[rcx \+ (0x\w+)\] ; mov eax, 1 ; shl rax, cl ; mov qword ptr \[rdx\], rax ; mov rax, rdx ; ret ')
K=[re.compile(r'mov qword ptr \[rdx\], (\w+) ; mov rax, rdx ; ret '),re.compile(r'movabs rax, (\w+) ; mov qword ptr \[rdx\], rax ; mov rax, rdx ; ret ')]
AND=re.compile(r'movsxd rax, dword ptr \[rcx \+ (0x\w+)\] ; (?:mov|movabs) [er]cx, (\w+) ; bts rcx, rax ; mov rax, rdx ; mov qword ptr \[rdx\], rcx ; ret ')
out={}; left=[]
def attr(c,o):
    n=[n for n,ty in fields(c) if o in offs(n) and ty=='ParticleAttributeIndex_t']
    # the output one, when an input of the same type shares the offset in another class
    if len(n)>1: n=[x for x in n if re.search('Output|Dest|Write|^m_nField$',x)] 
    if len(n)>1 and 'm_nFieldOutput' in n: n=['m_nFieldOutput']
    return n
for c,a in sorted(fn.items()):
    if a==0x18001fef0: continue
    t=' ; '.join(dis(a))
    m=K[0].fullmatch(t) or K[1].fullmatch(t)
    if m: out[c]=[hex(int(m[1],0))]; continue
    m=ONE.fullmatch(t); k='0x0'
    if not m:
        m=AND.fullmatch(t); k=hex(int(m[2],0)) if m else None
    if m:
        n=attr(c,int(m[1],16))
        if len(n)==1: out[c]=[k,n[0]]; continue
        left.append((c,m[1],n)); continue
    left.append((c,hex(a)))
# read by hand: masks built from the constants a class' code loads, and vf 0xf0 through vf 0x128 / 0x130
for c,m in (('C_INIT_StatusEffect',0x40b6fd),('C_INIT_StatusEffectCitadel',0x11b6bd),('C_INIT_StatusEffectTf',0x15b6bd),
            ('C_INIT_RandomRotationSpeed',1<<5),('C_INIT_RandomYaw',1<<12),('C_OP_SpinUpdate',1<<4)): out[c]=[hex(m)]
out['C_INIT_RandomRotation']=['0x0','m_nFieldOutput']
bits=lambda h: [i for i in range(64) if int(h,16)>>i&1]
rows={c:([bits(v[0]),v[1]] if len(v)>1 else [bits(v[0])]) for c,v in sorted(out.items())}
note='particles_20261124.dll vf 0xf0 of every operator class (default 0x18001fef0: none): [attributes always written, field holding one more]; the conditional ones are in attribute-writes.ts'
s='{\n "source": '+json.dumps(note)+',\n "classes": {\n'+',\n'.join('  '+json.dumps(c)+': '+json.dumps(v) for c,v in rows.items())+'\n }\n}\n'
open(os.path.join(DATA,'particle_attribute_writes.json'),'w',newline='\n').write(s)
print(len(rows),'classes; not read here:'); print(*[x for x in left if x[0] not in out],sep='\n')

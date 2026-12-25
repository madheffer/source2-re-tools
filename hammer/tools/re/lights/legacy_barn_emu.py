"""hammer.dll 20261112's own Cmd_ConvertToBarnDoorLights 0x180145a50 in unicorn on one entity: the key getters answer from
a dict, the setters and the virtuals (SetClass, SetOrigin, SetAngles) are recorded in their order. The expected values of
web/src/lib/lights/legacy-light.vectors.json (without the "class" rows).

python tools/re/lights/legacy_barn_emu.py [cases per class] [out.json]
"""
import os, sys, json, struct, random
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..").replace("\\","/")
sys.path.insert(0,R+"/lights"); sys.path.insert(0,R+"/rnquery")
import rn_emu, hammer_emu
from hammer_emu import *
from unicorn.x86_const import *
import ctypes
t0=ctypes.WinDLL(os.path.abspath(os.path.join(rn_emu.BIN,"tier0_20261112.dll")))
lg=t0.V_log2f; lg.restype,lg.argtypes=ctypes.c_float,[ctypes.c_float]
def cstr(uc,p):
    b=b""
    while p:
        c=bytes(uc.mem_read(p,1))
        if c==b"\0": break
        b+=c; p+=1
    return b.decode()
cur={}
import capstone
def _he(self):
    # only the mathlib / light code this command runs, not the whole .text (a minute of disassembly)
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64); md.skipdata=True; md.detail=True
    for lo,hi in ((0x180145a50,0x180147200),(0x1807dc000,0x1807de000),(0x180bf0000,0x180c40000)):
        for i in md.disasm(bytes(self.img[lo-self.base:hi-self.base]),lo):
            if i.mnemonic=="dpps": self.u.hook_add(UC_HOOK_CODE,self._dpps,begin=i.address,end=i.address,user_data=i)
            if i.mnemonic in ("rsqrtps","rsqrtss","rcpps","rcpss"): self.u.hook_add(UC_HOOK_CODE,self._estimate,begin=i.address,end=i.address,user_data=(i.mnemonic,i.op_str,i.size))
rn_emu.Emu._hook_estimates=_he
H={}
def h_log(uc):
    uc.reg_write(UC_X86_REG_XMM0,fbits(lg(bitsf(uc.reg_read(UC_X86_REG_XMM0)&0xffffffff)))); e._ret(uc)
def h_cmp(uc):
    a=cstr(uc,uc.reg_read(UC_X86_REG_RCX)).lower(); b=cstr(uc,uc.reg_read(UC_X86_REG_RDX)).lower()
    uc.reg_write(UC_X86_REG_RAX,0 if a==b else 1); e._ret(uc)
mc=None
e=HammerEmu(extra={b"V_log2f":h_log,b"GetLastError":lambda uc:(uc.reg_write(UC_X86_REG_RAX,0),e._ret(uc)),b"SetLastError":lambda uc:e._ret(uc),b"V_stricmp_fast":h_cmp})
u=e.u
BRK0=e.brk; maxc=e.put(struct.pack("<f",16384.0)); 
for d in e.pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports:
        if i.name==b"g_flConfigMaxCoord": MAXIAT=i.address; u.mem_write(i.address,struct.pack("<Q",maxc))
def hook(addr,fn): u.hook_add(UC_HOOK_CODE,lambda uc,a,s,d:fn(uc),begin=addr,end=addr)
def ret(v=None):
    def f(uc):
        if v is not None: uc.reg_write(UC_X86_REG_RAX,v)
        e._ret(uc)
    return f
rd=lambda uc,r:uc.reg_read(r)
RCX,RDX,R8,R9=UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9
def getf(uc):
    k=cstr(uc,rd(uc,RDX)); d=rd(uc,UC_X86_REG_XMM2)&0xffffffff
    v=cur["keys"].get(k); uc.reg_write(UC_X86_REG_XMM0, fbits(float(v)) if v is not None else d); e._ret(uc)
def geti(uc):
    k=cstr(uc,rd(uc,RDX)); d=rd(uc,R8)&0xffffffff
    v=cur["keys"].get(k); uc.reg_write(UC_X86_REG_RAX,(int(float(v))&0xffffffff) if v is not None else d); e._ret(uc)
def gets(uc):
    v=cur["keys"].get(cstr(uc,rd(uc,RDX))); uc.reg_write(UC_X86_REG_RAX, e.put(str(v).encode()+b"\0") if v is not None else rd(uc,R8)); e._ret(uc)
colfn=0x180bfdbe0
def getcol(uc):  # sscanf + 0x180bfdbe0: the latter's own code is jumped to
    v=cur["keys"].get(cstr(uc,rd(uc,R8)))
    if v is None:
        uc.mem_write(rd(uc,RDX),bytes(uc.mem_read(rd(uc,R9),12))); uc.reg_write(UC_X86_REG_RAX,rd(uc,RDX)); e._ret(uc); return
    c=[int(x)&255 for x in v.split()][:3]
    uc.reg_write(RCX,rd(uc,RDX)); uc.reg_write(RDX,e.put(bytes(c+[255]))); uc.reg_write(UC_X86_REG_RIP,colfn)
def rec(kind,fn):
    def f(uc):
        cur["out"].append([kind,cstr(uc,rd(uc,RDX))]+fn(uc)); e._ret(uc)
    return f
rf=lambda p,n:list(struct.unpack("<%df"%n,bytes(u.mem_read(p,4*n))))
hook(0x1808378e0,getf); hook(0x1808379c0,geti); hook(0x1808374c0,geti); hook(0x1808373e0,gets); hook(0x180837a90,getcol)
hook(0x18083e7b0,rec("f",lambda uc:[bitsf(rd(uc,UC_X86_REG_XMM2)&0xffffffff)]))
hook(0x18083e850,rec("v",lambda uc:rf(rd(uc,R8),3)))
hook(0x18083e6d0,rec("c",lambda uc:list(bytes(uc.mem_read(rd(uc,R8),3)))))
hook(0x18083e800,rec("i",lambda uc:[struct.unpack("<i",struct.pack("<I",rd(uc,R8)&0xffffffff))[0]]))
hook(0x18083e430,rec("s",lambda uc:[cstr(uc,rd(uc,R8))]))
hook(0x180834850,rec("rm",lambda uc:[]))
def isclass(uc): uc.reg_write(UC_X86_REG_RAX,1 if cstr(uc,rd(uc,RDX))==cur["cls"] else 0); e._ret(uc)
hook(0x180833640,isclass)
def seln(uc):
    v=rd(uc,RDX); arr=e.put(struct.pack("<Q",cur["node"])); uc.mem_write(v,struct.pack("<iIQII",1,0,arr,1,0x80000000)); e._ret(uc)
hook(0x18089fca0,seln)
def names(uc): pass
# virtuals: a stub page per slot
vt=e.put(b"\0"*0x900)
def virt(off,fn): u.mem_write(vt+off,struct.pack("<Q",e._stub(fn)))
virt(0x770,ret(1))
virt(0x860,rec("class",lambda uc:[]))
def pos(k):
    def f(uc): cur["out"].append([k,""]+rf(rd(uc,RDX),3)); e._ret(uc)
    return f
virt(0x88,pos("origin")); virt(0x90,pos("angles"))
def xf(uc):
    uc.mem_write(rd(uc,RDX),cur["mat"]); uc.reg_write(UC_X86_REG_RAX,rd(uc,RDX)); e._ret(uc)
virt(0xa0,xf)
dm=e.put(b"\0"*0x400); elem=e.put(b"\0"*0x200)
def getelem(uc):
    uc.mem_write(elem+0x98,struct.pack("<Q",cur["name"])); uc.reg_write(UC_X86_REG_RAX,elem); e._ret(uc)
u.mem_write(dm+0xa8,struct.pack("<Q",e._stub(getelem)))
dmo=e.put(struct.pack("<Q",dm))
node=e.put(b"\0"*0x1000); u.mem_write(node,struct.pack("<Q",vt)); u.mem_write(node+0x538,struct.pack("<I",5))
sel=e.put(b"\0"*0x1000); doc=e.put(b"\0"*0x1000); u.mem_write(doc+0x130,struct.pack("<Q",sel))
sess=e.put(b"\0"*0x1000); u.mem_write(sess+0x138,struct.pack("<Q",doc))
hooks_done=False
def run(cls,keys,origin,angles,verbose=False):
    e.brk=max(e.heap_keep,cur.get("top",0)) if False else BRK
    e.u.mem_write(e.base,e.img); u.mem_write(MAXIAT,struct.pack("<Q",maxc)); u.mem_write(PM,struct.pack("<Q",dmo)); u.mem_write(0x1821dea90,struct.pack("<i",1))
    a=e.putf(*angles); o=e.putf(*origin); m=e.putf(*([0.0]*12))
    e.call(0x180bf51f0,(a,o,m))
    cur.update(cls=cls,keys=keys,out=[],node=node,mat=bytes(u.mem_read(m,48)),name=e.put(cls.encode()+b"\0"))
    e.call(0x180145a50,(sess,))
    return cur["out"]
hook(0x18086dcb0,ret(0)); hook(0x18086e500,ret()); hook(0x18086dd10,rec("mark",lambda uc:[]) if False else ret())
TLS=0x7fe00000; u.mem_map(TLS,0x10000)
from unicorn.x86_const import UC_X86_REG_GS_BASE
u.reg_write(UC_X86_REG_GS_BASE,TLS); u.mem_write(TLS+0x58,struct.pack("<Q",TLS+0x1000)); u.mem_write(TLS+0x1000,struct.pack("<Q",TLS+0x2000)*64)
u.mem_write(TLS+0x2228,struct.pack("<i",-2147483648))
def ih(uc): uc.mem_write(rd(uc,RCX),struct.pack("<i",-1)); e._ret(uc)
hook(0x1815b9a78,ret()); hook(0x181592620,ih); hook(0x1815925b4,ret())
PM=0x1821b6968; BRK=e.brk+0x100000

from legacy_cases import case
if __name__=="__main__":
    r=random.Random(27); out=[]
    fix=[("light_spot",{},[0.,0.,0.],[0.,0.,0.]),("light_omni",{},[0.,0.,0.],[0.,0.,0.]),("light_ortho",{},[0.,0.,0.],[0.,0.,0.]),
      ("light_spot",{"brightness":"0","color":"255 255 255"},[8.,16.,24.],[90.,0.,0.]),("light_ortho",{"brightness":"0"},[8.,16.,24.],[90.,0.,0.]),
      ("light_ortho",{"color":"255 255 255","ortholightwidth":"0"},[8.,16.,24.],[0.,0.,0.]),
      ("light_spot",{"color":"255 255 255","outerconeangle":"0"},[8.,16.,24.],[0.,0.,0.]),("light_spot",{"color":"255 255 255","outerconeangle":"90"},[8.,16.,24.],[0.,0.,0.]),
      ("light_spot",{"color":"255 255 255","range":"1"},[8.,16.,24.],[0.,0.,0.])]
    cs=fix+[case(r,c) for c in ["light_spot","light_ortho","light_omni"]*(int(sys.argv[1]) if len(sys.argv)>1 else 2)]
    for cls,k,o,a in cs:
        try: res=run(cls,k,o,a)
        except RuntimeError as x: res=str(x)
        out.append({"cls":cls,"keys":k,"origin":o,"angles":a,"out":res})
    def nn(v): return ("nan" if v!=v else "inf" if v>0 else "-inf") if isinstance(v,float) and (v!=v or v in(float("inf"),float("-inf"))) else v
    for x in out:
        if isinstance(x["out"],list): x["out"]=[[nn(v) for v in w] for w in x["out"]]
    open(sys.argv[2] if len(sys.argv)>2 else "barn.json","w").write("[\n"+",\n".join(json.dumps(x) for x in out)+"\n]\n")

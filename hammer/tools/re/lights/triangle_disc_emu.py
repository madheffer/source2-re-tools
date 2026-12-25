"""Run hammer.dll 0x1803c3bb0 (triangle area inside the brush disc) on random cases: triangle_disc_emu.py out.json
writes [a, b, c, p, r, float bits] rows; web/src/features/vertex-normal-paint/triangle-disc-area.vectors.json holds a pick."""
import sys, random, json, struct, ctypes
import hammer_emu as H
from unicorn.x86_const import *
t0=ctypes.WinDLL(H.os.path.abspath(H.os.path.join(H.rn_emu.BIN,"tier0_20261112.dll")))
crt=ctypes.CDLL("ucrtbase.dll")
def n1(fn):
    fn.restype,fn.argtypes=ctypes.c_float,[ctypes.c_float]
    def h(uc):
        uc.reg_write(UC_X86_REG_XMM0,H.fbits(fn(H.bitsf(uc.reg_read(UC_X86_REG_XMM0)&0xffffffff)))); E._ret(uc)
    return h
def isnan(uc):
    d=struct.unpack('<d',struct.pack('<Q',uc.reg_read(UC_X86_REG_XMM0)&(2**64-1)))[0]
    uc.reg_write(UC_X86_REG_RAX,int(d!=d)); E._ret(uc)
E=H.HammerEmu(extra={b"V_acosf":n1(t0.V_acosf),b"V_isnand":isnan})
random.seed(7); out=[]
f=H.f32
for k in range(1500):
    s=random.choice([8,64,200])
    a,b,c=[[f(random.uniform(-s,s)) for _ in range(3)] for _ in range(3)]
    if k%5==0:
        for v in (a,b,c): v[2]=0.0
    if k%4==0: # grid aligned
        a,b,c=[[float(round(x/16)*16) for x in v] for v in (a,b,c)]
    w=[random.random() for _ in range(3)]; t=sum(w)
    p=[f((a[i]*w[0]+b[i]*w[1]+c[i]*w[2])/t+random.uniform(-s,s)*random.choice([0,.1,.5])) for i in range(3)]
    r=f(s*random.choice([.1,.3,.6,1,1.5,2])*random.uniform(.5,1.2))
    E.brk=E.heap_keep; q=[E.putf(*v) for v in (a,b,c,p)]
    try: E.call(0x1803c3bb0,(0,q[0],q[1],q[2]),(q[3],('f',r),0)); v=E.xmm0f()
    except Exception as e: print(k,e); break
    out.append([a,b,c,p,r,H.fbits(v)])
json.dump(out,open(sys.argv[1],'w'))
print(len(out))

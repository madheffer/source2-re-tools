# MergePolys stage cases for merge_emu.py (writes c2.json; merge-polys.vectors.json = these cases + the dll's results)
import json, struct, random, math
f32=lambda x: struct.unpack('<f',struct.pack('<f',x))[0]
def tri_normal(pos,a,b,c):
    ax,ay,az=pos[3*a:3*a+3]; bx,by,bz=pos[3*b:3*b+3]; cx,cy,cz=pos[3*c:3*c+3]
    e1=(bx-ax,by-ay,bz-az); e2=(cx-ax,cy-ay,cz-az)
    n=(e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0])
    l=math.sqrt(sum(x*x for x in n)); return [x/l for x in n]
def grid(rng, n, s=10.0, jit=0.0, zf=None, diag='rand', drop=0.0):
    pos=[]
    for j in range(n+1):
        for i in range(n+1):
            x=i*s+(rng.uniform(-jit,jit) if 0<i<n else 0); y=j*s+(rng.uniform(-jit,jit) if 0<j<n else 0)
            pos += [x, y, zf(x,y) if zf else 0.0]
    polys=[]
    idx=lambda i,j: j*(n+1)+i
    for j in range(n):
        for i in range(n):
            if rng.random()<drop: continue
            a,b,c,d=idx(i,j),idx(i+1,j),idx(i+1,j+1),idx(i,j+1)
            t = [(a,b,c),(a,c,d)] if (diag=='a' or (diag=='rand' and rng.random()<0.5)) else [(a,b,d),(b,c,d)]
            for x in t: polys.append({"count":3,"verts":list(x),"normal":tri_normal(pos,*x)})
    return pos, polys
def fan(rng, k, r=20.0):
    # a polygon fan around a centre with collinear-ish rim points (T-junction like)
    pos=[0.0,0.0,0.0]
    for i in range(k):
        a=2*math.pi*i/k; pos += [r*math.cos(a), r*math.sin(a), 0.0]
    polys=[]
    for i in range(k):
        a,b=1+i,1+(i+1)%k
        polys.append({"count":3,"verts":[0,a,b],"normal":tri_normal(pos,0,a,b)})
    return pos, polys
args=[f32(8.0),f32(4.0),f32(1e-5),f32(0.1),f32(0.0),f32(0.01),6]
cases=[]
rng=random.Random(7)
for n in (2,3,4,5):
    for diag in ('a','b','rand'):
        cases.append(("grid%d%s"%(n,diag),)+grid(rng,n,diag=diag))
for k in range(8):
    cases.append(("jit%d"%k,)+grid(rng,4,jit=2.5,diag='rand'))
for k in range(6):
    cases.append(("hill%d"%k,)+grid(rng,4,jit=1.0,zf=lambda x,y: 0.02*(x-20)*(y-20)/10 + 0.3*math.sin(x/7)))
for k in range(6):
    cases.append(("holes%d"%k,)+grid(rng,5,jit=1.5,drop=0.15))
for k in (5,6,7,8,12):
    cases.append(("fan%d"%k,)+fan(rng,k))
out=[{"name":c[0],"fn":"stage","pos":c[1],"polys":c[2],"args":args} for c in cases]
json.dump(out, open('c2.json','w'))
print(len(out))

import json, math, random
random.seed(1234)
def grid(nx, ny, f, holes=0.0, flip=0.0, step=16.0):
    v=[];t=[]
    for j in range(ny):
        for i in range(nx):
            x=i*step; y=j*step; v += [x,y,f(x,y)]
    for j in range(ny-1):
        for i in range(nx-1):
            if random.random() < holes: continue
            a=j*nx+i; b=a+1; c=a+nx; d=c+1
            tri=[[a,b,d],[a,d,c]] if (i+j)%2==0 else [[a,b,c],[b,d,c]]
            for tr in tri:
                if random.random() < flip: tr=[tr[0],tr[2],tr[1]]
                t += tr
    return v,t
def boxgrid(n, s):
    # a closed cube, each face an n×n grid
    v=[];t=[];idx={}
    def vid(p):
        k=tuple(round(c,6) for c in p)
        if k not in idx: idx[k]=len(v)//3; v.extend(p)
        return idx[k]
    for axis in range(3):
        for sgn in (-1,1):
            for j in range(n):
                for i in range(n):
                    def P(ii,jj):
                        u=-s+2*s*ii/n; w=-s+2*s*jj/n
                        p=[0,0,0]; p[axis]=sgn*s; p[(axis+1)%3]=u; p[(axis+2)%3]=w; return p
                    a=vid(P(i,j)); b=vid(P(i+1,j)); c=vid(P(i,j+1)); d=vid(P(i+1,j+1))
                    if sgn>0: t += [a,b,d,a,d,c]
                    else: t += [a,d,b,a,c,d]
    return v,t
def cyl(nu, nv, r, h):
    v=[];t=[]
    for j in range(nv):
        for i in range(nu):
            a=2*math.pi*i/nu; v += [r*math.cos(a), r*math.sin(a), h*j/(nv-1)]
    for j in range(nv-1):
        for i in range(nu):
            a=j*nu+i; b=j*nu+(i+1)%nu; c=a+nu; d=b+nu
            t += [a,b,d,a,d,c]
    return v,t
def soup(n, k):
    v=[random.uniform(-50,50) for _ in range(3*n)]
    t=[]
    for _ in range(k):
        tr=random.sample(range(n),3); t += tr
    return v,t
cases=[]
R=random.uniform
for _ in range(10):
    n=random.randint(4,14); amp=R(0,8); fr=R(0.01,0.1)
    v,t=grid(n, random.randint(4,14), lambda x,y: amp*math.sin(x*fr)*math.cos(y*fr) + R(-0.3,0.3), holes=R(0,0.2), flip=0.0)
    cases.append({"v":v,"t":t,"e":10**R(-3,4)})
for _ in range(4):
    v,t=grid(8,8,lambda x,y:R(-1,1), holes=0.1, flip=0.15)
    cases.append({"v":v,"t":t,"e":10**R(-1,3)})
for n in (1,2,3,4):
    v,t=boxgrid(n, 32.0); cases.append({"v":v,"t":t,"e":10**R(-2,3)})
v,t=boxgrid(3,32.0); v=[c+R(-0.5,0.5) for c in v]; cases.append({"v":v,"t":t,"e":5.0})
for _ in range(3):
    v,t=cyl(random.randint(6,16), random.randint(2,6), R(10,80), R(20,200)); cases.append({"v":v,"t":t,"e":10**R(-1,4)})
for _ in range(4):
    v,t=soup(random.randint(6,30), random.randint(4,40)); cases.append({"v":v,"t":t,"e":10**R(0,5)})
# duplicate triangles + a degenerate (collinear) triangle on a grid
v,t=grid(6,6,lambda x,y:0.0); t += t[0:6]; v += [0,0,0, 8,0,0, 24,0,0]; n=len(v)//3; t += [n-3,n-2,n-1]
cases.append({"v":v,"t":t,"e":1.0})
v,t=grid(7,7,lambda x,y:0.0); cases.append({"v":v,"t":t,"e":0.0})
v,t=grid(9,5,lambda x,y:(x*0.3 if x<64 else 64*0.3+(x-64)*-0.2)); cases.append({"v":v,"t":t,"e":2.0})
# a fold: two sheets glued back to back along a border
v,t=grid(5,5,lambda x,y:0.0); m=len(v)//3; t2=[[c,b,a] for a,b,c in zip(t[0::3],t[1::3],t[2::3])]
for tr in t2: t += tr
cases.append({"v":v,"t":t,"e":3.0})
json.dump(cases, open("cases2.json","w"))
print(len(cases))

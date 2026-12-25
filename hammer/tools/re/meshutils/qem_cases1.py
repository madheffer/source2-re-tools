import json, math, random
random.seed(7)
def grid(n, noise, z=lambda x,y:0.0):
    v=[];t=[]
    for j in range(n):
        for i in range(n):
            x=i*16.0; y=j*16.0
            v += [x, y, z(x,y) + (random.uniform(-noise,noise) if noise else 0.0)]
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i; b=a+1; c=a+n; d=c+1
            if (i+j)%2==0: t += [a,b,d, a,d,c]
            else: t += [a,b,c, b,d,c]
    return v,t
def sphere(nu, nv, r):
    v=[0,0,r]; t=[]
    for j in range(1,nv):
        th=math.pi*j/nv
        for i in range(nu):
            ph=2*math.pi*i/nu
            v += [r*math.sin(th)*math.cos(ph), r*math.sin(th)*math.sin(ph), r*math.cos(th)]
    v += [0,0,-r]
    S=len(v)//3-1
    for i in range(nu): t += [0, 1+i, 1+(i+1)%nu]
    for j in range(nv-2):
        for i in range(nu):
            a=1+j*nu+i; b=1+j*nu+(i+1)%nu; c=a+nu; d=b+nu
            t += [a,c,b, b,c,d]
    for i in range(nu):
        a=1+(nv-2)*nu+i; b=1+(nv-2)*nu+(i+1)%nu
        t += [a,S,b]
    return v,t
cases=[]
for (v,t),e in [(grid(6,0),0.01),(grid(8,0.5),1.0),(grid(8,0.5),100.0),(grid(10,0,lambda x,y:0.05*x*x/16),4.0),
                (sphere(12,8,64.0),1.0),(sphere(12,8,64.0),50.0),(sphere(16,10,100.0),1e6),(grid(12,2.0),25.0)]:
    cases.append({"v":v,"t":t,"e":e})
json.dump(cases, open("cases.json","w"))

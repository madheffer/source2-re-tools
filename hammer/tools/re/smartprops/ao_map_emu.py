"""ao_map_emu.py -- ao_emu.py's solver job on what a map holds and its random worlds do not: axis-aligned boxes and height
fields on the grid, far from the origin, mirrored and turned placements, groups of placements, corners as starts, normals of
other lengths (0 too), meshes with disable shadows, up to 32 samples a side.

    python ao_map_emu.py <trig.json> <out.json> [cases] [seed]
"""
import json
import math
import random
import struct
import sys

from ao_emu import AoEmu, run_case, targets, f32


def box(x0,y0,z0,x1,y1,z1):
    c=lambda i:[f32(x1 if i&1 else x0),f32(y1 if i&2 else y0),f32(z1 if i&4 else z0)]
    q=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
    o=[]
    for a,b,cc,d in q:
        o+= [[c(a),c(b),c(cc)],[c(a),c(cc),c(d)]]
    return o


def grid(n,s,z):
    o=[]
    for i in range(n):
        for j in range(n):
            p=lambda a,b:[f32(a*s),f32(b*s),f32(z+8*math.sin(a*1.3)*math.cos(b))]
            o+=[[p(i,j),p(i+1,j),p(i+1,j+1)],[p(i,j),p(i+1,j+1),p(i,j+1)]]
    return o


def M(rng,big):
    t=[rng.choice([-1,1])*rng.randrange(0,64)*(128 if big else 16) for _ in range(3)]
    k=rng.random()
    if k<.5: r=[1,0,0,0,1,0,0,0,1]
    elif k<.7: r=[0,-1,0,1,0,0,0,0,1]
    elif k<.8: r=[-1,0,0,0,1,0,0,0,1]
    else:
        a=rng.uniform(0,6.28);s=rng.choice([1,1,2,.5]);r=[math.cos(a)*s,-math.sin(a)*s,0,math.sin(a)*s,math.cos(a)*s,0,0,0,rng.choice([1,s,-1])]
    return [f32(v) for v in (r[0],r[1],r[2],t[0],r[3],r[4],r[5],t[1],r[6],r[7],r[8],t[2]//4)]


def main():
    cnt = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 77)
    em, cases = AoEmu(json.load(open(sys.argv[1]))), []
    while len(cases)<cnt:
        envs=[{"flags":0,"tris":[],"insts":[]}]
        for _ in range(rng.randint(2,5)):
            k=rng.random();g=lambda:rng.randrange(-16,16)*16
            if k<.6:
                t=[]
                for _ in range(rng.choice([1,1,3,20])):
                    x,y,z=g(),g(),g();t+=box(x,y,z,x+rng.choice([16,64,128,256]),y+rng.choice([16,64,128]),z+rng.choice([8,64,192]))
            else: t=grid(rng.choice([4,12,30]),rng.choice([16,32]),g())
            envs.append({"flags":rng.choice([0,0,0,0x2000,0xa000]),"tris":[{"p":p,"flags":rng.choice([0]*12+[1,2,0x20,0x40])} for p in t],"insts":[]})
        big=rng.random()<.4;leaves=list(range(1,len(envs)))
        if rng.random()<.4:
            envs.append({"flags":0,"tris":[],"insts":[{"env":e,"M":M(rng,False)} for e in leaves]});leaves.append(len(envs)-1)
        for _ in range(rng.randint(2,14)): envs[0]["insts"].append({"env":rng.choice(leaves),"M":M(rng,big)})
        if rng.random()<.4: envs[0]["tris"]=[{"p":p,"flags":0} for p in [[[-9000.,-9000.,-33.],[9000.,-9000.,-33.],[9000.,9000.,-33.]],[[-9000.,-9000.,-33.],[9000.,9000.,-33.],[-9000.,9000.,-33.]]]]
        c={"envs":envs};tr=targets(c)
        c["N"]=rng.choice([4,8,8,16,24,32,7,11]);c["distance"]=f32(rng.choice([32,128,256,2048,1e5]));c["offset"]=f32(rng.choice([.01,.05,.1,1,-1]))
        c["p"]=[];c["n"]=[]
        for _ in range(6):
            t=rng.choice(tr);c["p"].append([f32(v) for v in rng.choice(t)])
            u=[t[1][k]-t[0][k] for k in range(3)];v=[t[2][k]-t[0][k] for k in range(3)]
            n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];m=math.sqrt(sum(x*x for x in n)) or 1
            s=rng.choice([1,-1,1])*rng.choice([1,1,1,2.5]);n=[f32(x/m*s) for x in n]
            c["n"].append(rng.choice([n,n,n,n,[0.,0.,0.]]))
        run_case(em,c);cases.append(c)
    json.dump(cases, open(sys.argv[2], "w"), separators=(",", ":"))
    v = [struct.unpack("<f", struct.pack("<I", x))[0] for c in cases for x in c["out"]]
    print("corners", len(v), "open", sum(x == 1 for x in v), "partly", sum(0 < x < 1 for x in v))


if __name__ == "__main__":
    main()

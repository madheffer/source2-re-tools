"""Random legacy lights (light_spot, light_ortho, light_omni) for legacy_barn_emu.py and legacy_upgrade_emu.py."""
from rn_emu import f32

def g(x): return repr(round(x,3))
def case(r,cls):
    k={}
    def put(n,v,p=0.8):
        if r.random()<p: k[n]=str(v)
    put("color"," ".join(str(r.randint(0,255)) for _ in range(3)),.9)
    put("brightness",g(r.choice([r.uniform(0.01,30),1,2.5,0.3])),.9); put("brightnessscale",g(r.uniform(.2,4)),.3)
    put("range",g(r.choice([r.uniform(1,4000),512,2048,0.4,99999])),.85)
    for a in ("attenuation0","attenuation1","attenuation2"): put(a,g(r.choice([0,1,r.uniform(0,2),0.0005])),.6)
    if cls=="light_spot": put("innerconeangle",g(r.uniform(0,45))); put("outerconeangle",g(r.uniform(5,85)))
    if cls=="light_ortho": put("ortholightwidth",g(r.uniform(1,2000))); put("ortholightheight",g(r.uniform(1,2000))); put("angulardiameter",g(r.uniform(0,5)),.5)
    else: put("lightsourceradius",g(r.uniform(0,20)),.5)
    put("directlight",r.randint(0,3),.6); put("baked_light_indexing",r.randint(-1,2),.5); put("bouncelight",r.randint(-1,2),.3)
    put("renderspecular",r.randint(0,1),.6); put("indirectlight",r.randint(0,2),.5)
    put("fog_lighting",r.randint(0,4),.7); put("fogcontributionstrength",g(r.choice([0,0.02,1,r.uniform(0.03,4)])),.7)
    put("style",r.randint(0,12),.7); put("priority",r.randint(0,1),.5); put("lightgroup",r.choice(["","g1"]),.5); put("pattern",r.choice(["","aaz"]),.5)
    put("shadowtexturewidth",r.choice([0,512]),.5); put("shadowtextureheight",r.choice([0,512]),.5); put("nearclipplane",g(r.uniform(1,9)),.4)
    o=[f32(r.uniform(-9000,9000)) if r.random()<.7 else float(r.randint(-64,64)*16) for _ in range(3)]
    a=r.choice([[0.,0.,0.],[90.,0.,0.],[-90.,30.,0.],[45.,90.,0.]]) if r.random()<.35 else [f32(r.uniform(-89,89)),f32(r.uniform(0,360)),f32(r.uniform(-180,180))]
    return cls,k,o,a

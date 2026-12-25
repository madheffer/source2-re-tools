import ctypes,random,struct,json
t0=ctypes.WinDLL(r"D:\_cursor projects\cs2-hammer-browser\tools\re\binaries\tier0_20261112.dll")
f=t0.V_vsnprintf; f.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_void_p]
b=ctypes.create_string_buffer(512)
def p(fmt,x):
    f(ctypes.addressof(b),512,fmt,ctypes.addressof(ctypes.c_double(x))); return b.value.decode()
for fm,x in [(b"%g",123456.5),(b"%g",123457.5),(b"%g",1234565),(b"%g",1234575),(b"%g",100000.5),(b"%.2g",0.125),(b"%.2g",0.375),(b"%g",100.0625),(b"%g",-0.0),(b"%f",0.0078125),(b"%f",-0.0),(b"%f",-1e-9),(b"%g",-1e-9),(b"%g",float('nan')),(b"%.2f",12.125),(b"%.1f",0.25),(b"%.3f",0.0625),(b"%lg",3.4641)]: print(fm,x,p(fm,x))
random.seed(1); cases=[]
for _ in range(250):
    k=random.randrange(6)
    if k<4: x=random.randrange(1,1<<24)/2**random.randrange(0,14)
    elif k==4: x=struct.unpack('f',struct.pack('f',random.uniform(-1,1)*10**random.randrange(-7,12)))[0]
    else: x=float(random.randrange(200000,2**24))+random.choice([.5,.25])
    if random.random()<.3: x=-x
    P=random.choice([6,6,6,2,3,10]); cases.append([x,P,p(b"%%.%dg"%P,x)])
import sys; json.dump({"tool":"tier0_20261112 V_vsnprintf %.<n>g called natively (tools/re/printf_g_native.py)","cases":cases},open(sys.argv[1],"w",newline="\n"),separators=(",",":"))

import json,sys,base64,struct
d=json.load(open(sys.argv[1])); s=d[sys.argv[2]]['spirv']
b=base64.b64decode(s) if isinstance(s,str) else bytes(s)
w=struct.unpack('<%dI'%(len(b)//4),b)
i=5; offs={}; names={}
while i<len(w):
    op=w[i]&0xffff; n=w[i]>>16
    if op==72 and w[i+3]==35: offs.setdefault(w[i+1],{})[w[i+2]]=w[i+4]
    if op==71 and w[i+2]==6: offs.setdefault(('stride',),{})[w[i+1]]=w[i+3]
    i+=n
for sid in map(int,sys.argv[3:]):
    print(sid, {k:hex(v) for k,v in sorted(offs.get(sid,{}).items())})
print('strides',offs.get(('stride',)))

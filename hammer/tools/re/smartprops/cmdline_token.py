"""tier0 CCommandLine token (0x18005e3bf -> 0x18005f220): lower-case MurmurHash2, seed 0x31415926 (h = len ^ seed).
cmdline_token.py <hex token>: hash every string of tools/re/binaries/*.dll (bare, -, +) and print the matches.
Used for the isEditorView switch 0x9ab9ddf (docs/re/SMART_PROPS_HAMMER.md 8.1)."""
import re, glob, sys
M=0x5bd1e995
def mm(s):
    d=s.lower().encode('latin1'); n=len(d); h=(0x31415926^n)&0xffffffff; i=0
    while n-i>=4:
        k=int.from_bytes(d[i:i+4],'little'); k=(k*M)&0xffffffff; k^=k>>24; k=(k*M)&0xffffffff
        h=(h*M)&0xffffffff; h^=k; i+=4
    r=n-i
    if r==3: h^=d[i+2]<<16
    if r>=2: h^=d[i+1]<<8
    if r>=1: h^=d[i]; h=(h*M)&0xffffffff
    h^=h>>13; h=(h*M)&0xffffffff; h^=h>>15
    return h
T=int(sys.argv[1],16)
seen=set()
for f in glob.glob(r'D:/_cursor projects/cs2-hammer-browser/tools/re/binaries/*.dll'):
    b=open(f,'rb').read()
    for m in re.finditer(rb'[\x20-\x7e]{2,64}', b):
        s=m.group().decode('latin1')
        for t in {s, '-'+s, '+'+s, s.split(' ')[0], s.strip('-+ ')}:
            if t in seen: continue
            seen.add(t)
            if mm(t)==T: print('HIT', repr(t), f.split('/')[-1])
print('tried', len(seen))

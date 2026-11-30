import json,sys
d=json.load(open(sys.argv[1])); f=d['functions']
mode=sys.argv[2]
for t in sys.argv[3:]:
    if mode=='ref': print(t,'refd by',[a for a,v in f.items() if t in v['refs']])
    elif mode=='call': print(t,'called by',[a for a,v in f.items() if t in v['calls']])
    elif mode=='calls': print(t,'calls',f[t]['calls'], 'strs', f[t].get('strings'))

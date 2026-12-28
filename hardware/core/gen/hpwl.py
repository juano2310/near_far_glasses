import json,math,sys
d=json.load(open(__file__.rsplit('/',2)[0]+'/build/geo.json')); N={}
for p in d['pads']:
    if p['net'] and not p['net'].startswith('unconn'): N.setdefault(p['net'],[]).append(p['pos'])
def mst(P):
    T=[P[0]];R=P[1:];s=0
    while R:
        a,b=min(((q,min(math.dist(q,t) for t in T)) for q in R),key=lambda t:t[1]); s+=b;T.append(a);R.remove(a)
    return s
r={}
try:
    for n,l,w,x1,y1,x2,y2 in json.load(open(__file__.rsplit('/',2)[0]+'/build/routes.json'))['seg']: r[n]=r.get(n,0)+math.dist((x1,y1),(x2,y2))
except Exception: pass
t=0
L=sorted(((mst(v),n,len(v)) for n,v in N.items() if len(v)>1 and n!='GND'),reverse=True)
print('sum mst',round(sum(l[0] for l in L),1),'routed',round(sum(r.values()),1))
print(' '.join(f'{n.split("/")[-1]}:{m:.1f}/{r.get(n,0):.1f}({k})' for m,n,k in L))

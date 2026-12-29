import json,math,itertools,sys
C=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'cands_pre.json'))
LO=float(sys.argv[2]) if len(sys.argv)>2 else 320
byp={}
for c in C: byp.setdefault(c['player'],[]).append(c)
P=list(byp); STEP=0.02; S={0:(0.0,[])}
for pl in P:
    N=dict(S)
    for b,(v,l) in S.items():
        for c in byp[pl]:
            nb=min(b+int(round(-math.log(c['price'])/STEP)),400)
            nv=v+math.log(c['p'])
            if nb not in N or N[nb][0]<nv: N[nb]=(nv,l+[c])
    S=N
best=None
for b,(v,l) in S.items():
    pa=math.prod(c['price'] for c in l)
    if 1/pa>=LO and (best is None or v>best[0]): best=(v,l)
v,l=best; pa=math.prod(c['price'] for c in l)
print('n',len(l),'posted',round(1/pa),'joint model %',round(math.exp(v)*100,3))
for c in l: print(' ',c['game'],c['player'],c['side'],c['leg'],round(c['p'],3),c['price'])
json.dump(l,open('chosen_'+str(int(LO))+'.json','w'),indent=1)

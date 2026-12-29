import json,math,collections,sys
LO=float(sys.argv[1])
C=[c for c in json.load(open('live_cands.json')) if c['p']>=0.72 and c['price']<=0.96 and c['p']>=c['price']]
by=collections.defaultdict(list)
for c in C: by[c['player']].append(c)
best={k:min(v,key=lambda c: math.log(c['p'])/math.log(c['price'])) for k,v in by.items()}
L=sorted(best.values(),key=lambda c: math.log(c['p'])/math.log(c['price']))
S=[];pa=1;pm=1
for c in L:
    S.append(c);pa*=c['price'];pm*=c['p']
    if 1/pa>=LO: break
print('n',len(S),'posted',round(1/pa),'model',round(pm,3))
json.dump(dict(legs=S),open('chosen_live.json','w'),indent=1)

import json,math,collections,sys
AMIN=float(sys.argv[4]) if len(sys.argv)>4 else 0.6
LO=float(sys.argv[1]);OUT=sys.argv[2];QMIN=float(sys.argv[3])
P=json.load(open('live_cands.json'));GL=json.load(open('gl_cands.json'))
C=[]
for c in GL:
    a=c['ask_now']
    if not(AMIN<=a<=0.95):continue
    q=0.5*c['p']+0.5*a
    if q>=max(QMIN,a-0.04): c['q']=q;c['key']=c['game']+('|total' if 'Total' in c['leg'] else '|side');C.append(c)
for c in P:
    a=c['ask_now']
    if not(AMIN<=a<=0.95) or c['p']<a-0.04 or c['p']-a>0.15:continue
    q=0.7*c['p']+0.3*a
    if q>=QMIN: c['q']=q;c['key']=c['player'];C.append(c)
by=collections.defaultdict(list)
for c in C: by[c['key']].append(c)
best=sorted([min(v,key=lambda c:math.log(c['q'])/math.log(c['ask_now'])) for v in by.values()],key=lambda c:math.log(c['q'])/math.log(c['ask_now']))
S=[];pa=1;pm=1
for c in best:
    S.append(c);pa*=c['ask_now'];pm*=c['q']
    if 1/pa>=LO: break
print('n',len(S),'posted',round(1/pa,1),'model',round(pm,3),'avail',len(best))
for c in sorted(S,key=lambda c:c['game']): print(c['game'],'|','GAME' if c['player'].startswith('GAME') else c['player'],c['team'],c['leg'],round(c['q'],2),c['ask_now'])
for c in S: c['price']=c['ask_now']
json.dump(dict(legs=S),open(OUT,'w'),indent=1)

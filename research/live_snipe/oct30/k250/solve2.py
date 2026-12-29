# Best joint-Model combo with posted >= LO: one leg per player, <=CAP legs/game, <=NMAX legs total.
import json,math,sys
import os
C=json.load(open('cands_pre.json'))+([] if os.environ.get('PREONLY') else [c for c in json.load(open('cands_live.json')) if c['p']>=float(os.environ.get('LIVEMIN','0'))])
LO=float(sys.argv[1]); CAP=int(sys.argv[2]); NMAX=int(sys.argv[3]); EXCL=set(sys.argv[4].split(',')) if len(sys.argv)>4 else set()
C=[c for c in C if c['player'] not in EXCL]
STEP=0.02; MAXB=int(math.log(LO*1.6)/STEP)+1
def add(S,key,v,l):
    if key not in S or S[key][0]<v: S[key]=(v,l)
G={}
for c in C: G.setdefault(c['game'],{}).setdefault(c['player'],[]).append(c)
T={(0,0):(0.0,[])}
for g,pl in G.items():
    S={(0,0):(0.0,[])}
    for p,cs in pl.items():
        N=dict(S)
        for (b,n),(v,l) in S.items():
            if n>=CAP: continue
            for c in cs: add(N,(min(b+int(round(-math.log(c['price'])/STEP)),MAXB),n+1),v+math.log(c['p']),l+[c])
        S=N
    N=dict(T)
    for (b,n),(v,l) in T.items():
        for (b2,n2),(v2,l2) in S.items():
            if n2==0 or n+n2>NMAX: continue
            add(N,(min(b+b2,MAXB),n+n2),v+v2,l+l2)
    T=N
ok=[(v,l) for (b,n),(v,l) in T.items() if 1/math.prod(c['price'] for c in l)>=LO]
v,l=max(ok,key=lambda t:t[0]); pa=math.prod(c['price'] for c in l)
mk=math.prod(c['book_nb'] if c.get('live') else (c['book_nb'] if c['side']=='yes' else 1-c['book_nb']) for c in l)
print(f"n {len(l)} posted {1/pa:.0f}x joint Model {math.exp(v)*100:.2f}% book/market {mk*100:.2f}%")
for c in sorted(l,key=lambda c:c['game']): print(' ','LIVE' if c.get('live') else 'PRE ',c['game'],c['player'],c['side'],c['leg'],round(c['p'],3),c['price'])
json.dump(dict(prod_ask=pa,joint_model=math.exp(v),legs=l),open(f'chosen2_{int(LO)}_{CAP}_{NMAX}.json','w'),indent=1)

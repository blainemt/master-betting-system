"""NBA prop frozen panels Nov 5-12 (Kalshi quotes, prospective freezes): side legs bucketed by min(model, ask); hit - ask (game-cluster CI).
Same loader/outcome rule as side_split.py. Paper only."""
import gzip,json,math,random,os
ROOT='/workspace/master-betting';os.chdir(f'{ROOT}/research/grok_work/daily_panel')
exec(open(f'{ROOT}/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
P={'2026-11-05':'../lateout_retro/panel_2026-11-05_frozen.jsonl.gz','2026-11-06':'../lateout_retro/panel_2026-11-06_frozen.jsonl.gz',
 '2026-11-07':'../lateout_retro/panel_2026-11-07_frozen.jsonl.gz','2026-11-10':'../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz',
 '2026-11-11':'panel_2026-11-11_frozen.jsonl.gz','2026-11-12':'panel_2026-11-12_frozen.jsonl.gz'}
legs=[]
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];Bx={g:box(g) for g in {r['g'] for r in R}}
    for r in R:
        s=Bx[r['g']].get(r['player'])
        if s is None:continue
        y=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']))
        for ps,ms,ys,a in ((r['p'],r['m'],y,r.get('over_ask')),(1-r['p'],1-r['m'],1-y,r.get('under_ask'))):
            if a and 0<a<1:legs.append(dict(d=d,g=r['g'],p=ps,m=ms,a=a,y=ys))
def boot(X,f,seed=32):
    G={};[G.setdefault(x['g'],[]).append(f(x)) for x in X];gs=list(G);random.seed(seed);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return [round(sum(f(x) for x in X)/len(X),4),[round(bs[50],4),round(bs[1949],4)]]
out={'n_legs':len(legs),'games':len({x['g'] for x in legs})}
E=[.60,.65,.70,.75,.80,.85,.90,.95,1.0]
for lo,hi in zip(E,E[1:]):
    B=[x for x in legs if lo<=min(x['p'],x['a'])<hi]
    if B:out[f'{lo:.2f}-{hi:.2f}']=dict(n=len(B),hit=round(sum(x['y'] for x in B)/len(B),3),ask=round(sum(x['a'] for x in B)/len(B),3),model=round(sum(x['p'] for x in B)/len(B),3),
        hit_minus_ask=boot(B,lambda x:x['y']-x['a']),log_edge_per_logmult=round(math.log(sum(x['y'] for x in B)/len(B))/math.log(sum(x['a'] for x in B)/len(B)),3))
json.dump(out,open(f'{ROOT}/research/rules_eval_2026-11-12/panels.json','w'),indent=1);print(json.dumps(out,indent=0))
# Pre-stated follow-up (after seeing buckets): is the price of payout (k = ln hit / ln ask) worse for >=0.85 legs than 0.70-0.85? game-cluster bootstrap.
M=100/0.914
def kgrp(X):
    h=sum(x['y'] for x in X)/len(X);a=sum(x['a'] for x in X)/len(X);return math.log(h)/math.log(a)
A=[x for x in legs if .70<=min(x['p'],x['a'])<.85];Bh=[x for x in legs if min(x['p'],x['a'])>=.85];A75=[x for x in legs if .75<=min(x['p'],x['a'])<.85]
G={};[G.setdefault(x['g'],[]).append(x) for x in legs];gs=list(G);random.seed(4);dk=[];kA=[];kB=[];k75=[]
for _ in range(2000):
    s=[x for g in [random.choice(gs) for _ in gs] for x in G[g]]
    a=[x for x in s if .70<=min(x['p'],x['a'])<.85];b=[x for x in s if min(x['p'],x['a'])>=.85];c=[x for x in s if .75<=min(x['p'],x['a'])<.85]
    kA.append(kgrp(a));kB.append(kgrp(b));k75.append(kgrp(c));dk.append(kB[-1]-kA[-1])
for v in (dk,kA,kB,k75):v.sort()
ci=lambda v:[round(v[50],3),round(v[1949],3)]
pw=lambda k:round(100*(1/M)**k,3)
out2=dict(k_70_85=[round(kgrp(A),3),ci(kA)],k_75_85=[round(kgrp(A75),3),ci(k75)],k_85plus=[round(kgrp(Bh),3),ci(kB)],diff_85plus_minus_70_85=[round(kgrp(Bh)-kgrp(A),3),ci(dk)],
  pwin_100x_pct=dict(fair=pw(1.0),legs_70_85=pw(kgrp(A)),legs_75_85=pw(kgrp(A75)),legs_85plus=pw(kgrp(Bh))),
  legs_needed_100x=dict(legs_70_85=round(math.log(M)/-math.log(sum(x['a'] for x in A)/len(A)),1),legs_85plus=round(math.log(M)/-math.log(sum(x['a'] for x in Bh)/len(Bh)),1)))
json.dump(out2,open(f'{ROOT}/research/rules_eval_2026-11-12/panels_k.json','w'),indent=1);print(json.dumps(out2))

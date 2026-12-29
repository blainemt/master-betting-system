"""Registered pooled Test B (PROTOCOL_2026-11-11 amendment 02:25): big-gap legs (model side>=0.70, model-market>=0.10) pooled over Nov 5-11 frozen panels.
Report hit vs model vs market vs ask, game-cluster CIs. Also agreement legs for contrast. No fitting. Paper only."""
import sys,gzip,json,math,random
ROOT='/workspace/master-betting'
exec(open(f'{ROOT}/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
P={'2026-11-05':'../lateout_retro/panel_2026-11-05_frozen.jsonl.gz','2026-11-06':'../lateout_retro/panel_2026-11-06_frozen.jsonl.gz',
 '2026-11-07':'../lateout_retro/panel_2026-11-07_frozen.jsonl.gz','2026-11-10':'../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz',
 '2026-11-11':'panel_2026-11-11_frozen.jsonl.gz'}
legs=[];miss=0
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];Bx={g:box(g) for g in {r['g'] for r in R}}
    for r in R:
        s=Bx[r['g']].get(r['player'])
        if s is None:miss+=1;continue
        y=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']))
        for ps,ms,ys,a in ((r['p'],r['m'],y,r.get('over_ask')),(1-r['p'],1-r['m'],1-y,r.get('under_ask'))):
            if ps>=0.70:legs.append(dict(d=d,g=r["g"],p=ps,m=ms,y=ys,a=a,big=ps-ms>=0.10,side=("over" if ps==r["p"] else "under"),mk=r["market"]))
def boot(X,f,seed=32):
    G={};[G.setdefault(x['g'],[]).append(f(x)) for x in X];gs=list(G);random.seed(seed);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return [round(sum(f(x) for x in X)/len(X),4),[round(bs[50],4),round(bs[1949],4)]]
def summ(X):
    A=[x for x in X if x['a']]
    return dict(n=len(X),games=len({x['g'] for x in X}),hit=round(sum(x['y'] for x in X)/len(X),3),model=round(sum(x['p'] for x in X)/len(X),3),
      mkt=round(sum(x['m'] for x in X)/len(X),3),hit_minus_model=boot(X,lambda x:x['y']-x['p']),hit_minus_mkt=boot(X,lambda x:x['y']-x['m']),
      n_ask=len(A),hit_minus_ask=boot(A,lambda x:x['y']-x['a']) if A else None,
      per_date={d:(sum(1 for x in X if x['d']==d),round(sum(x['y'] for x in X if x['d']==d)/max(1,sum(1 for x in X if x['d']==d)),3)) for d in P})
# Pre-stated 2026-11-12 00:02 PT: selected-leg overconfidence by side. Legs with side prob>=0.70, gap<0.10 (agreement) and all.
# SUCCESS (under-overconfidence hypothesis) iff under legs hit-model CI<0 AND hit-ask CI<0 on agreement legs. Paper only.
out={}
for side in ('over','under'):
    for k,X in (('agree',[x for x in legs if x['side']==side and not x['big']]),('big',[x for x in legs if x['side']==side and x['big']])):
        if X:out[f'{side}_{k}']=summ(X)
out['success']=out['under_agree']['hit_minus_model'][1][1]<0 and out['under_agree']['hit_minus_ask'][1][1]<0
json.dump(out,open('side_split.json','w'),indent=1);print(json.dumps({k:(v if not isinstance(v,dict) else {kk:v[kk] for kk in ('n','games','hit','model','mkt','hit_minus_model','hit_minus_mkt','hit_minus_ask')}) for k,v in out.items()},indent=1))

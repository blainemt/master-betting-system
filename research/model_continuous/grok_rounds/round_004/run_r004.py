#!/usr/bin/env python3
"""Grok round 004: date-level falsification of r003 CBB-total overs shortfall. Read-only. Reuses run_r003.py cohort code by exec of its loading section."""
import json, sys, numpy as np, pandas as pd, subprocess, os
H=os.path.dirname(os.path.abspath(__file__)); R3=os.path.join(H,'..','round_003','run_r003.py')
src=open(R3).read(); cut=src.index("df=df[(df.ask>=.75)")
sys.argv=['x','--from','2026-12-03','--to','2026-12-09','--out','/dev/null']
g={}; exec(compile(src[:cut],'r003_load','exec'),g); df=g['df']
df=df[(df.ask>=.75)&(df.ask<=.97)&(df.bid>0)&(df.ask-df.bid<=.05+1e-9)].copy()
print('lead hours quantiles',df.lead.quantile([0,.5,.9,1]).round(2).tolist())
P=df[df.lead<=3].copy(); S=df[df.lead>3].copy(); print('primary',len(P),'stale',len(S))
q1=lambda z:(z[z.side=='yes'].y-z[z.side=='yes'].ask).mean()
def D(z):
    a=z[z.side=='yes']; b=z[z.side=='no']
    return (a.y-a.ask).mean()-(b.y-b.ask).mean() if len(a) and len(b) else float('nan')
def boot(s,fn,keys,B=5000):
    ix=s.groupby(keys).indices; ks=list(ix); rng=np.random.default_rng(20261210); v=[]
    for _ in range(B):
        x=fn(s.iloc[np.concatenate([ix[ks[i]] for i in rng.integers(0,len(ks),len(ks))])])
        if x==x: v.append(x)
    return [round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)]
o={'n_primary':len(P),'n_stale':len(S),'dates':sorted(P.date.unique().tolist())}
o['Q1_yes']=[round(float(q1(P)),4),boot(P,q1,'date')]; o['Q1_D']=[round(float(D(P)),4),boot(P,D,'date')]
o['Q2_lodo']={d:{'yes':round(float(q1(P[P.date!=d])),4),'D':round(float(D(P[P.date!=d])),4)} for d in o['dates']}
gm=[]
for (dt,gid),z in P.groupby(['date','game']):
    a=z[z.side=='yes']; b=z[z.side=='no']
    if len(a) and len(b): gm.append(dict(date=dt,game=gid,g=(a.y-a.ask).mean()-(b.y-b.ask).mean()))
G=pd.DataFrame(gm); rng=np.random.default_rng(20261210)
bs=[G.g.values[rng.integers(0,len(G),len(G))].mean() for _ in range(5000)]
o['Q3_paired']=dict(games=len(G),mean_g=round(float(G.g.mean()),4),ci=[round(float(np.percentile(bs,2.5)),4),round(float(np.percentile(bs,97.5)),4)],by_date={d:round(float(x),4) for d,x in G.groupby('date').g.mean().items()})
o['Q3_paired']['dates_neg']=int(sum(v<0 for v in o['Q3_paired']['by_date'].values()))
o['Q4_stale']=dict(n_yes=int((S.side=='yes').sum()),n_no=int((S.side=='no').sum()),yes=round(float(q1(S)),4) if (S.side=='yes').any() else None,D=round(float(D(S)),4) if len(S) else None)
Y=P[P.side=='yes']; byd=Y.groupby('date').apply(lambda z:z.y.mean()-z.ask.mean())
o['Q5_dates_yes_below_ask']=int((byd<0).sum()); o['Q5_by_date']={d:round(float(v),4) for d,v in byd.items()}
lodoD=[v['D'] for v in o['Q2_lodo'].values()]
ci=o['Q1_D'][1]
if ci[1]<0 and all(x<0 for x in lodoD): v='SURVIVES'
elif ci[0]<=0<=ci[1] and sum(x<-.03 for x in lodoD)<6: v='FALSIFIED'
else: v='WEAK'
o['verdict']=v
json.dump(o,open(os.path.join(H,'results.json'),'w'),indent=1); print(json.dumps(o,indent=1))

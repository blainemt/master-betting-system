#!/usr/bin/env python3
"""AFL-27 research only: deduplicated execution stress tests and ticket evaluation."""
import os,json,argparse,time,math,itertools
from pathlib import Path
import numpy as np,pandas as pd
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'));OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
OUT.mkdir(parents=True,exist_ok=True)
ap=argparse.ArgumentParser();ap.add_argument('--sport',required=True);a=ap.parse_args()
d=pd.read_parquet(IN/'legs.parquet')
assert (d.date<='2026-12-26').all()
d=d[(d.sport==a.sport)&~d.leg_type.eq('player_no')].sort_values(['date','game','ticker','side']).reset_index(drop=True)
rng=np.random.default_rng(27);start=time.time()
close=d.pre_spread.le({'NBA':6,'NFL':3.5,'NHL':1.5,'NCAAB':6,'NCAAF':3.5}.get(a.sport,3.5))
rules={
 'all_preferred':pd.Series(True,index=d.index),
 'dominant':d.dominant.eq(1),
 'dominant_close':d.dominant.eq(1)&close,
 'strong_favorite_close':d.team_open.ge(.6)&close,
 'underdog':d.dominant.eq(0),
 'positive_steam_90':d.steam.gt(0)&d.ask.ge(.9),
 'early':d.lead_min.ge(60),
 'tight_early':(d.ask-d.bid).le(.020001)&d.lead_min.ge(60),
 'starter_floor':d.leg_type.eq('player_yes')&d.starter_rate10.ge(.8)&d.prior_10g_hit_rate.ge(.8),
}
dates=np.array(sorted(d.date.unique()))
cut=dates[int(len(dates)*.5)] if len(dates) else '2026-12-26'
rows=[]

def stats(ret,dates_):
 ret=np.asarray(ret,float)
 if len(ret)==0:return dict(n=0,roi=None,t=0.)
 mu=float(ret.mean())
 g=pd.Series(ret-mu).groupby(np.asarray(dates_)).sum()
 k=len(g)
 se=math.sqrt(k/(k-1)*float((g*g).sum()))/len(ret) if k>1 else 0.
 return dict(n=int(len(ret)),dates=int(k),roi=mu,t=float(mu/se) if se>0 else 0.)

for name,m in rules.items():
 z=d[m.fillna(False)].copy()
 # One leg per game, choosing the highest pregame ask; no outcome used for selection.
 z=z.sort_values(['date','game','ask','ticker'],ascending=[True,True,False,True]).drop_duplicates('game')
 for period,q in [('early_half',z[z.date<cut]),('late_half',z[z.date>=cut]),('all',z)]:
  for slip in [0.,.01,.02]:
   price=np.minimum(q.ask.to_numpy()+slip,.99)
   cost=price+.07*price*(1-price)
   ret=(q.hit.to_numpy()-cost)/cost
   r=dict(kind='single',rule=name,period=period,slippage=slip,**stats(ret,q.date))
   if len(q)>=2:
    daily=pd.DataFrame(dict(date=q.date.to_numpy(),ret=ret)).groupby('date').ret.agg(['sum','count'])
    sums=daily['sum'].to_numpy();cnt=daily['count'].to_numpy()
    ix=rng.integers(0,len(daily),size=(3000,len(daily)))
    b=sums[ix].sum(1)/cnt[ix].sum(1)
    r.update(ci_low=float(np.quantile(b,.025)),ci_high=float(np.quantile(b,.975)),hit=float(q.hit.mean()))
   rows.append(r)

 # Monte Carlo tickets: sample distinct games within each date.
 for k in [3,5,8,12]:
  tickets=[]
  for date,g in z.groupby('date'):
   if len(g)<k:continue
   aa=g.ask.to_numpy();hh=g.hit.to_numpy()
   for _ in range(100):
    ix=rng.choice(len(g),size=k,replace=False)
    tickets.append((date,float(np.all(hh[ix]==1)),float(1/np.prod(aa[ix]))))
  for ratio in [.862,.629,.40]:
   if tickets:
    ds=[t[0] for t in tickets]
    ret=np.array([t[1]*t[2]*ratio-1 for t in tickets])
   else:ds=[];ret=np.array([])
   rows.append(dict(kind='ticket',rule=name,legs=k,rfq_ratio=ratio,**stats(ret,ds)))
 print(name,len(z),flush=True)

pd.DataFrame(rows).to_csv(OUT/'variants.csv',index=False)
with open(OUT/'multiple_testing_ledger.jsonl','w') as f:
 for i,r in enumerate(rows):
  f.write(json.dumps(dict(study='AFL-27',sport=a.sport,variant=i,**r))+chr(10))
res=dict(batch='AFL-27',sport=a.sport,rows=len(d),date_max=str(d.date.max()) if len(d) else None,
 variants=len(rows),runtime_s=time.time()-start,research_only=True,
 note='Some NFL rules were selected from AFL-26 on these same historical dates; this is a stress test, not independent confirmation. Simulated tickets overlap.')
(OUT/'result.json').write_text(json.dumps(res,indent=2))
print(json.dumps(res),flush=True)

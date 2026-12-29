#!/usr/bin/env python3
"""Fixed round 90 developmental test. No live or sealed data."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json, hashlib
import numpy as np
import pandas as pd
import pyarrow.dataset as ds

P=Path(__file__).resolve().parent
src=Path('research/offfeed_edges/data/nba_teamgame_credit.parquet')
cols=['gameId','teamTricode','season','arena','side','ast','fgm','blk','opp_fga','preb','g_fg_miss']
d=ds.dataset(src).to_table(columns=cols,filter=ds.field('season').isin([2022,2023,2024,2025])).to_pandas()
assert set(d.season.unique()) <= {2022,2023,2024,2025}
res={'source':str(src),'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'prereg':'round_90/PREREG.md','family_m':12,'tests':{},'limits':'exposed years; realized denominators; no market asks; game-only clusters'}
ps=[]; keys=[]
for j,(stat,num,den) in enumerate([('assists','ast','fgm'),('blocks','blk','opp_fga'),('rebounds','preb','g_fg_miss')]):
 x=d[['gameId','teamTricode','season','arena','side',num,den]].copy()
 good=(x[den]>0)&(x[num]>=0)&(x[num]<=x[den])&x[['gameId','teamTricode','season','arena','side',num,den]].notna().all(axis=1)
 x=x[good].copy(); x['rate']=x[num]/x[den]
 gam=x.groupby(['season','gameId']).agg(n=('side','size'),ns=('side','nunique'),na=('arena','nunique'),nt=('teamTricode','nunique'))
 ok=gam[(gam.n==2)&(gam.ns==2)&(gam.na==1)&(gam.nt==2)].index
 x=x.set_index(['season','gameId']).loc[ok].reset_index()
 x=x[x.side.isin(['home','vis'])]
 combined={1:[], -1:[]}; splits={1:{},-1:{}}
 for test_year in [2024,2025]:
  tr=x[x.season<test_year].copy(); te=x[x.season==test_year].copy()
  team=tr.groupby(['teamTricode','side'])[[num,den]].sum(); team['base']=team[num]/team[den]
  def residual(frame):
   z=frame.merge(team[['base']],on=['teamTricode','side'],how='inner',validate='many_to_one'); z['residual']=z.rate-z.base
   h=z[z.side=='home'][['gameId','arena','residual']].rename(columns={'residual':'home'}); a=z[z.side=='vis'][['gameId','arena','residual']].rename(columns={'residual':'away'})
   return h.merge(a,on=['gameId','arena'],validate='one_to_one').assign(diff=lambda y:y.home-y.away)
  train=residual(tr); test=residual(te)
  a=train.groupby('arena').agg(n=('diff','size'),total=('diff','sum')); a=a[a.n>=20];a['signal']=a.total/(a.n+30)
  test=test.merge(a[['signal']],left_on='arena',right_index=True,how='inner',validate='many_to_one')
  for direction in [1,-1]:
   v=test['diff'].to_numpy(); pred=direction*test.signal.to_numpy(); delta=v*v-(v-pred)**2
   combined[direction].extend(delta.tolist())
   splits[direction][str(test_year)]={'games':len(test),'arenas':int(test.arena.nunique()),'observed_diff':float(v.mean()) if len(v) else None,'forecast_mean':float(pred.mean()) if len(v) else None,'zero_mse':float(np.mean(v*v)) if len(v) else None,'adjusted_mse':float(np.mean((v-pred)**2)) if len(v) else None,'gain':float(delta.mean()) if len(v) else None}
 for k,direction in enumerate([1,-1]):
  arr=np.array(combined[direction]); rng=np.random.default_rng(90001+j*2+k); n=len(arr)
  if n:
   boots=[]; count=0
   for z in range(40):
    ids=rng.integers(0,n,size=(250,n)); boots.extend(arr[ids].mean(axis=1).tolist())
   for z in range(80): count+=int((np.abs(rng.choice([-1,1],size=(250,n))@arr)>=abs(arr.sum())-1e-15).sum())
   p=(count+1)/20001; ci=np.quantile(boots,[.025,.975]).tolist(); gain=float(arr.mean())
  else:p=1.;ci=None;gain=None
  key=f'{stat}_{"same" if direction==1 else "reverse"}';keys.append(key);ps.append(p)
  res['tests'][key]={'years':splits[direction],'pooled_games':n,'pooled_gain':gain,'ci95':ci,'p_two_sided':p}
ps.extend([1.]*6); m=len(ps); order=np.argsort(ps)
for method,factor in [('bh',1.),('by',sum(1/i for i in range(1,m+1)))]:
 q=np.ones(m);cur=1.
 for rank in range(m,0,-1):
  i=order[rank-1];cur=min(cur,ps[i]*m*factor/rank);q[i]=cur
 for i,key in enumerate(keys):res['tests'][key][method+'_q']=float(q[i])
for key in keys:
 t=res['tests'][key]; t['developmental_lead']=bool(t['ci95'] is not None and t['ci95'][0]>0 and t['by_q']<.10 and all(t['years'][str(y)]['games']>=30 and t['years'][str(y)]['gain']>0 for y in [2024,2025]))
(P/'results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
print(json.dumps(res,indent=2,allow_nan=False))

#!/usr/bin/env python3
import sys,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).parent))
import afl9_build_inputs as b

p=b.F/'jobs/afl9_build_inputs.py'
s=p.read_text()
old="   if sp=='NHL' and stat=='NHL Points':stat='NHLPoints'"
new="   if sp=='NBA' and stat=='3PM':stat='threes'\n   if sp=='NHL' and stat=='NHL Points':stat='NHLPoints'"
if "stat='threes'" not in s:
 assert old in s
 p.write_text(s.replace(old,new,1))

P=b.OUT/'fullboard_features.parquet'
B=pd.read_parquet(P)
h=b.pqread(b.C/'box_pg.parquet','date_et',['pid','date_et','season_label','team','name','tpm'])
h=h[h.season_label=='2026-27'].sort_values('date_et')
groups={}
for name,d in h.groupby('name'):
 groups.setdefault(b.full(name),[]).append(d)
fixed=0
for i,r in B[(B.sport=='NBA')&(B.family=='3PM')].iterrows():
 opts=groups.get(b.full(r.player_name),[])
 if len(opts)!=1:continue
 d=opts[0];pr=d[d.date_et<r.game_date].tail(10)
 if not len(pr):continue
 assert pr.date_et.max()<r.game_date
 vals=pr.tpm.to_numpy(float);mu=float(vals.mean());sd=float(vals.std());diff=float(r.line)-mu
 sign=1 if r.side=='yes' else -1
 valsout=dict(player_stat_mean10=mu,line_vs_player_mean10=diff,line_z_score=diff/max(sd,.5),
  side_cushion=-sign*diff/max(sd,.5),prior_side_rate10=float(np.mean(vals>r.line)) if r.side=='yes' else float(np.mean(vals<=r.line)),
  stat_trend=float(np.mean(vals[-3:])-mu)/max(sd,.5))
 for k,v in valsout.items():B.at[i,k]=v
 fixed+=1

# Separate pregame Kalshi-implied market context; not labeled as a closing line.
A=pd.read_parquet(b.F/'jobs/afl8_inputs/fullboard_legs.parquet',
 columns=['game_date','game_key','ticker','side','family','line','ask','bid','timing','minutes_to_tip'])
A=A[(A.game_date<=b.MAXD)&(A.timing=='pregame')&(A.side=='yes')&A.family.isin(['Spread','Total'])&A.line.notna()&A.bid.notna()].copy()
A['mid']=(A.ask+A.bid)/2
A=A[(A.ask-A.bid)<=.10]
A['dist']=(A.mid-.5).abs()
market={k:d for k,d in A.groupby(['game_key','family'])}
ms=np.full(len(B),np.nan);mt=np.full(len(B),np.nan)
for (gk),idx in B.groupby('game_key').indices.items():
 for fam,arr in [('Spread',ms),('Total',mt)]:
  d=market.get((gk,fam))
  if d is None:continue
  times=d.minutes_to_tip.to_numpy(float);dist=d.dist.to_numpy(float);lines=d.line.to_numpy(float)
  target=B.minutes_to_tip.to_numpy(float)[idx]
  cache={}
  for i,t in zip(idx,target):
   if t not in cache:
    ok=times>=t-1e-6
    cache[t]=abs(float(lines[np.flatnonzero(ok)[np.argmin(dist[ok])]])) if ok.any() else np.nan
   arr[i]=cache[t]
B['kalshi_pregame_abs_spread']=ms.astype('float32')
B['kalshi_pregame_total']=mt.astype('float32')
B.to_parquet(P,index=False,compression='zstd')
m=json.load(open(b.OUT/'inputs_meta.json'))
for sp,d in B.groupby('sport'):
 m['coverage'][sp].update(line_z_score=int(d.line_z_score.notna().sum()),kalshi_pregame_abs_spread=int(d.kalshi_pregame_abs_spread.notna().sum()))
m['verification'][P.name].update(rows=len(B),bytes=P.stat().st_size,sha256=hashlib.sha256(P.read_bytes()).hexdigest())
m['notes']=[
 'Only confirmed-pregame real Kalshi asks >=0.80 retained; unknown-timing fs_forward rows excluded.',
 'Player histories restricted to current season and strictly earlier dates.',
 'NBA box_pg records dnp=0 throughout; dnp_rate10 is inferred from missed prior team games.',
 'NFL minutes use offensive snaps; NFL starter_rate10 uses prior offensive snap share >=50%.',
 'NFL weekly injury reports have no publication timestamp; joined to the same scheduled week as pregame reports.',
 'Closing lines are the last pregame lines and may postdate an earlier Kalshi quote.',
 'NFL and college candles record yes bid and yes ask. Kalshi opposite ask is the exchange-equivalent complement of the observed bid, never 1 minus the favorite ask.',
 'College closing-line export does not overlap NCAAF board dates; separate Kalshi pregame market context added.'
]
json.dump(m,open(b.OUT/'inputs_meta.json','w'),indent=2)
print('fixed',fixed);print(json.dumps(m['coverage'],indent=1))

#!/usr/bin/env python3
"""Independently reconstruct final PBP totals and prior-date player rates."""
import collections, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson

root=Path('research/model_continuous/round_151')
a=pd.read_csv(root/'reconciliation_rows.csv.gz',dtype={'gid':str,'pid':str})
fields=['pts','reb','ast','tpm']
b=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','date','min',*fields]].copy()
b['gid']=b.gid.astype(str); b['pid']=b.pid.astype(str)
b=b.dropna(subset=['date','min',*fields]); b=b[b['min']>0].copy()
assert not b.duplicated(['gid','pid']).any()
b['one']=1
# Batch every player-date before shifting; no same-date final enters its own prior.
daily=b.groupby(['pid','date'],as_index=False,sort=True)[['one',*fields]].sum()
for col in ['one',*fields]:
 daily['prior_'+col]=daily.groupby('pid',sort=False)[col].cumsum()-daily[col]
b=b.merge(daily[['pid','date','prior_one',*[f'prior_{x}' for x in fields]]],on=['pid','date'],validate='many_to_one')
needed=b[b.gid.isin(set(a.gid))].copy()
x=a.merge(needed,on=['gid','pid'],validate='many_to_one')
assert len(x)==len(a)
assert (x.prior_one>=5).all()
thresholds={'pts':10,'reb':2,'ast':2,'tpm':2,'pra':15}
indices={'pts':['pts'],'reb':['reb'],'ast':['ast'],'tpm':['tpm'],'pra':['pts','reb','ast']}
for market,g in x.groupby('market'):
 ix=indices[market]
 actual=(g[ix].sum(axis=1)>=thresholds[market]).astype(int)
 mean=g[['prior_'+v for v in ix]].sum(axis=1)/g.prior_one
 assert (mean>0).all() and (actual.to_numpy()==g.y.to_numpy()).all()
 assert np.allclose(poisson.sf(thresholds[market]-1,mean),g.pregame_p,atol=1e-10,rtol=0)
# Recalculate full-game PBP stat counters directly for each game.
reconciled=0
for gid,g in x.groupby('gid',sort=False):
 plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 pcount=collections.defaultdict(collections.Counter)
 for play in plays:
  ids=play.get('ath') or []
  if not ids: continue
  pid=str(ids[0]); text=play.get('x') or ''; low=text.lower(); typ=play.get('t') or ''
  if ' makes ' in text:
   val=1 if 'free throw' in low else 3 if ('three point' in low or 'three pointer' in low) else 2
   pcount[pid]['pts']+=val
   if val==3:pcount[pid]['tpm']+=1
   if ' assists)' in text and len(ids)>=2:pcount[str(ids[1])]['ast']+=1
  if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in low:pcount[pid]['reb']+=1
 for r in g.itertuples(index=False):
  expected=int(any(getattr(r,k)!=pcount[r.pid][k] for k in indices[r.market]))
  assert r.excluded==expected,(gid,r.pid,r.market)
  reconciled+=1
summary=json.loads((root/'reconciliation_selection.json').read_text())
for (m,e),g in a.groupby(['market','excluded']):
 v=summary['groups'][m+('_excluded' if e else '_included')]
 assert v['n']==len(g) and v['games']==g.gid.nunique() and v['hits']==int(g.y.sum())
 assert abs(v['mean_prior_p']-math.fsum(g.pregame_p)/len(g))<1e-10
out={'verified_player_game_markets':len(a),'verified_reconciliation_flags':reconciled,'games':int(a.gid.nunique()),'method':'Independently rebuild per-player daily prior aggregates, box hit flags and full-game PBP stat counters; compare all player-game-market rows and aggregate results; 1e-10 probability tolerance.'}
(root/'reconciliation_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))

#!/usr/bin/env python3
"""Independently recompute arithmetic, key coverage and selected event prefixes."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import xlogy
from scipy.stats import poisson
root=Path('research/model_continuous');out=root/'round_156'
x=pd.read_csv(out/'excluded_snapshots.csv.gz',dtype={'gid':str,'pid':str})
old=pd.read_csv(root/'round_125/live_clock_rows.csv.gz',dtype={'gid':str,'pid':str})
sel=pd.read_csv(root/'round_151/reconciliation_rows.csv.gz',dtype={'gid':str,'pid':str})
res=json.loads((out/'exclusion_sensitivity.json').read_text())
keys=['gid','pid','market']; m=x.merge(sel,on=keys,how='left',suffixes=('','_expected'),validate='many_to_one')
assert len(x)==4*int((sel.excluded==1).sum()) and (m.excluded_expected==1).all() and (m.y==m.y_expected).all()
assert np.allclose(poisson.sf(m.threshold-1,m['mean']),m.pregame_p,rtol=0,atol=1e-10)
assert not x.duplicated(keys+['bucket']).any()
for name,d in [('excluded',x),('included',old),('combined',pd.concat([old,x],ignore_index=True))]:
 y=d.y.to_numpy(); pc=d.p_clock.to_numpy(); pi=d.p_ignore.to_numpy()
 delta=np.mean((pc-y)**2-(pi-y)**2)
 def logloss(p):
  p=np.clip(p,.001,.999); return -xlogy(y,p)-xlogy(1-y,1-p)
 ld=np.mean(logloss(pc)-logloss(pi)); expected=res['overall'][name]
 assert len(d)==expected['n'] and d.gid.nunique()==expected['games']
 assert abs(delta-expected['brier_delta'])<1e-11 and abs(ld-expected['ll_delta'])<1e-11
 b=(pc-y)**2-(pi-y)**2; l=logloss(pc)-logloss(pi)
 sums=pd.DataFrame({'gid':d.gid.to_numpy(),'b':b,'l':l}).groupby('gid').agg({'b':['sum','size'],'l':'sum'})
 rng=np.random.default_rng(156); samples=rng.integers(len(sums),size=(2000,len(sums)))
 weights=sums[('b','size')].to_numpy()[samples].sum(axis=1)
 ci_b=np.quantile(sums[('b','sum')].to_numpy()[samples].sum(axis=1)/weights,[.025,.975]);ci_l=np.quantile(sums[('l','sum')].to_numpy()[samples].sum(axis=1)/weights,[.025,.975])
 assert np.allclose(ci_b,expected['game_bootstrap_95ci']['brier'],atol=1e-11) and np.allclose(ci_l,expected['game_bootstrap_95ci']['logloss'],atol=1e-11)
 for market,g in d.groupby('market'):
  e=res['by_market'][market][name]; yy=g.y.to_numpy(); pp=g.p_clock.to_numpy();qq=g.p_ignore.to_numpy()
  dd=np.mean((pp-yy)**2-(qq-yy)**2)
  lld=np.mean(-xlogy(yy,np.clip(pp,.001,.999))-xlogy(1-yy,1-np.clip(pp,.001,.999))+xlogy(yy,np.clip(qq,.001,.999))+xlogy(1-yy,1-np.clip(qq,.001,.999)))
  assert abs(dd-e['brier_delta'])<1e-11 and abs(lld-e['ll_delta'])<1e-11
 assert np.allclose(pc,np.where(d.current>=d.threshold,1,poisson.sf(d.threshold-d.current-1,d['mean']*d.remaining/48)) if name=='excluded' else pc,rtol=0,atol=1e-10)
for market,g in x.groupby('market'):
 expected=res['by_market'][market]['excluded'];assert len(g)==expected['n']
 assert int((g.current>g.final).sum())==expected['prefix_gt_final']
 assert int(((g.current>=g.threshold)&(g.y==0)).sum())==expected['premature_hit']
games=sorted(x.gid.unique()); sample=[games[i] for i in np.linspace(0,len(games)-1,5,dtype=int)]
checked=0
for gid in sample:
 plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 buckets={}; seq=[]
 for e in plays:
  seq.append(e);per=e['p'];typ=e.get('t','');clock=str(e.get('c',''))
  try:
   parts=clock.split(':');seconds=float(parts[-1])+(60*int(parts[0]) if len(parts)==2 else 0)
  except ValueError:continue
  b=f'Q{per}' if per in (1,2,3) and typ=='End Period' else ('Q4_last6' if per==4 and 0<seconds<=360 else None)
  if b and b not in buckets:buckets[b]=list(seq)
 for row in x[x.gid==gid].itertuples(index=False):
  counts=[0,0,0,0]
  for e in buckets[row.bucket]:
   ids=[str(i) for i in (e.get('ath') or [])];t=e.get('x') or '';lo=t.lower();typ=e.get('t') or ''
   if ids and ids[0]==row.pid:
    if ' makes ' in t:
     is3='three point' in lo or 'three pointer' in lo
     counts[0]+=1 if 'free throw' in lo else 3 if is3 else 2
     counts[3]+=int(is3 and 'free throw' not in lo)
    if typ in ('Offensive Rebound','Defensive Rebound') and ' rebound' in lo:counts[1]+=1
   if ' makes ' in t and ' assists)' in t and len(ids)>=2 and ids[1]==row.pid:counts[2]+=1
  idx={'pts':[0],'reb':[1],'ast':[2],'tpm':[3],'pra':[0,1,2]}[row.market]
  assert sum(counts[i] for i in idx)==row.current
  checked+=1
verification={'excluded_keys':len(x)//4,'excluded_snapshots':len(x),'keys_and_box_hits_match_round151':True,'probability_and_score_arithmetic_checked':True,'market_scores_and_bootstrap_intervals_checked':True,'five_sample_games':sample,'prefix_snapshots_reconstructed_in_sample':checked}
(out/'sensitivity_verification.json').write_text(json.dumps(verification,indent=2)+'\n');print(json.dumps(verification,indent=2))

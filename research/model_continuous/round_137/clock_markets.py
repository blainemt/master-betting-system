#!/usr/bin/env python3
"""Game-clustered uncertainty for the frozen replay's original market splits."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous')
original=json.loads((root/'round_125/live_clock_results.json').read_text())
r=pd.read_csv(root/'round_125/live_clock_rows.csv.gz',dtype={'gid':str,'pid':str})
assert len(r)==original['overall']['n'] and r.gid.nunique()==original['overall']['games']
y=r.y.to_numpy(); pi=r.p_ignore.to_numpy(); pc=r.p_clock.to_numpy()
def loss(p):
 p=np.clip(p,.001,.999)
 return -y*np.log(p)-(1-y)*np.log(1-p)
r['bd']=(pc-y)**2-(pi-y)**2; r['ld']=loss(pc)-loss(pi)
rng=np.random.default_rng(137); out={}
for name,v in r.groupby('market',sort=True):
 old=original['by_market'][name]
 assert len(v)==old['n'] and abs(v.bd.mean()-old['brier_clock_minus_ignore'])<1e-12 and abs(v.ld.mean()-old['ll_clock_minus_ignore'])<1e-12
 g=v.groupby('gid',sort=True).agg(b=('bd','sum'), l=('ld','sum'), n=('bd','size'))
 a=g.to_numpy(); draws=np.empty((2000,2))
 for i in range(2000):
  sampled=a[rng.integers(0,len(a),len(a))].sum(axis=0); draws[i]=sampled[:2]/sampled[2]
 out[name]={'n':len(v),'games':len(g),'hits':int(v.y.sum()),'brier_difference':float(v.bd.mean()),'brier_ci':np.quantile(draws[:,0],[.025,.975]).tolist(),'logloss_difference':float(v.ld.mean()),'logloss_ci':np.quantile(draws[:,1],[.025,.975]).tolist()}
result={'source':'round_125/live_clock_rows.csv.gz','n':len(r),'games':int(r.gid.nunique()),'dates':int(r.date.nunique()),'n_ask':0,'resamples':2000,'seed':137,'markets':out,'note':'Historical exposed replay, no synchronized live asks; within-market whole-game bootstrap; no new scores.'}
(root/'round_137/clock_markets.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))

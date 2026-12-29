#!/usr/bin/env python3
"""Check metrics and resampling from saved forecasts, without refitting/source rebuild."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import false_discovery_control
P=Path(__file__).resolve().parent
r=json.loads((P/'results.json').read_text()); names=['high_ridge','high_unpenalized','low_ridge','low_unpenalized']; checks={}
def bootstrap(delta,group,seed):
 _,idx=np.unique(group,return_inverse=True); sums=np.bincount(idx,weights=delta); counts=np.bincount(idx);rng=np.random.default_rng(seed); vals=[]
 for _ in range(40):
  ix=rng.integers(0,len(sums),(250,len(sums)));vals.extend((sums[ix].sum(axis=1)/counts[ix].sum(axis=1)).tolist())
 return np.quantile(vals,[.025,.975])
def flip(delta,group,seed):
 _,idx=np.unique(group,return_inverse=True);sums=np.bincount(idx,weights=delta);rng=np.random.default_rng(seed);n=0
 for _ in range(80):n+=int((np.abs(rng.choice([-1,1],size=(250,len(sums)))@sums)>=abs(sums.sum())-1e-12).sum())
 return (n+1)/20001
for i,name in enumerate(names):
 d=pd.read_csv(P/f'predictions_{name}.csv.gz',dtype={'gid':str});y=d.y.to_numpy();a=d.base.to_numpy();b=d.challenger.to_numpy();delta=(-y*np.log(a)-(1-y)*np.log1p(-a))-(-y*np.log(b)-(1-y)*np.log1p(-b));z=r['results'][name]['pooled']
 checks[name]={'unique_game':bool(not d.gid.duplicated().any()),'target_matches':bool(np.array_equal(y,(d.total.gt(240.5) if name.startswith('high') else d.total.lt(210.5)).astype(int))),'turnover_range':bool(np.isclose(d[['hchange','achange']].to_numpy()*5,np.rint(d[['hchange','achange']].to_numpy()*5)).all() and d[['hchange','achange']].to_numpy().min()>=0 and d[['hchange','achange']].to_numpy().max()<=1),'gain_matches':bool(np.isclose(delta.mean(),z['gain'],atol=1e-12)),'baseline_ll_matches':bool(np.isclose((-y*np.log(a)-(1-y)*np.log1p(-a)).mean(),z['base_ll'],atol=1e-12)),'challenger_brier_matches':bool(np.isclose(np.mean((y-b)**2),z['challenger_brier'],atol=1e-12)),'season_gains_match':all(np.isclose(delta[d.season.eq(s)].mean(),r['results'][name][s]['gain'],atol=1e-12) for s in ['2024-25','2025-26']),'game_ci':bool(np.allclose(bootstrap(delta,d.gid,13600+2*i),z['ci_game'],atol=1e-12)),'date_ci':bool(np.allclose(bootstrap(delta,d.date,13601+2*i),z['ci_date'],atol=1e-12)),'signflip':bool(np.isclose(flip(delta,d.date,13700+i),r['results'][name]['p_two_sided']))}
p=np.array([r['results'][name]['p_two_sided'] for name in names]+[1,1]);bh=false_discovery_control(p,method='bh');by=false_discovery_control(p,method='by')
for i,name in enumerate(names):checks[name]['bh_by_match']=bool(np.isclose(bh[i],r['results'][name]['bh_q']) and np.isclose(by[i],r['results'][name]['by_q']))
output={'checks':checks,'all_pass':all(all(c.values()) for c in checks.values()),'limitations':'Checks saved validation forecasts and inference; does not rebuild histories, refit models, independently authenticate source availability, or validate native prices.'}
(P/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output,indent=2));assert output['all_pass']

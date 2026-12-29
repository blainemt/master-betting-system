"""Recompute evaluation statistics from saved forecasts, not features or fitted models."""
import os
for x in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[x]='1'
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control
p=Path(__file__).resolve().parent
r=json.loads((p/'results_b.json').read_text()); names=['high_ridge','low_ridge']; pv=[]; checks={}
for i,name in enumerate(names):
 d=pd.read_csv(p/f'predictions_b_{name}.csv.gz',dtype={'gid':str})
 assert d.gid.is_unique and len(d)==sum(r['eligibility'][season]['games'] for season in ['2024-25','2025-26'])
 assert ((d.hot_b2b==d.hot*d.hb2b)&(d.aot_b2b==d.aot*d.ab2b)).all()
 y=d.y.to_numpy(); a=d.base.to_numpy(); b=d.challenger.to_numpy()
 assert np.array_equal(y,(d.total.to_numpy()>240.5 if name.startswith('high') else d.total.to_numpy()<210.5).astype(int))
 delta=-(y*np.log(a)+(1-y)*np.log1p(-a))+(y*np.log(b)+(1-y)*np.log1p(-b))
 assert abs(delta.mean()-r['results'][name]['pooled']['gain'])<1e-12
 for season in ['2024-25','2025-26']:
  assert abs(delta[d.season==season].mean()-r['results'][name][season]['gain'])<1e-12
 cis=[]
 for field,seed in [('gid',13600+2*i),('date',13601+2*i)]:
  _,idx=np.unique(d[field],return_inverse=True); sums=np.bincount(idx,weights=delta); cnt=np.bincount(idx);rng=np.random.default_rng(seed); out=[]
  for _ in range(40):
   ix=rng.integers(0,len(sums),(250,len(sums)));out.extend((sums[ix].sum(axis=1)/cnt[ix].sum(axis=1)).tolist())
  cis.append(np.quantile(out,[.025,.975]))
 assert np.allclose(cis[0],r['results'][name]['pooled']['ci_game'],atol=1e-12)
 assert np.allclose(cis[1],r['results'][name]['pooled']['ci_date'],atol=1e-12)
 _,idx=np.unique(d.date,return_inverse=True);sums=np.bincount(idx,weights=delta);rng=np.random.default_rng(13500+2*i);n=0
 for _ in range(80): n+=int((np.abs(rng.choice([-1,1],size=(250,len(sums)))@sums)>=abs(sums.sum())-1e-12).sum())
 pv.append((n+1)/20001); assert pv[-1]==r['results'][name]['p_two_sided']
 checks[name]={'n':len(d),'gain_checked':True,'bootstrap_checked':True,'sign_flip_checked':True}
for method,key in [('bh','bh_q'),('by','by_q')]:
 vals=false_discovery_control(np.array(pv+[1.,1.]),method=method)
 for i,name in enumerate(names):assert abs(vals[i]-r['results'][name][key])<1e-12
(p/'verification.json').write_text(json.dumps({'checked':checks,'multiple_testing_checked':True,'limitations':'Uses saved model predictions; does not independently reconstruct source features, fit models, or authenticate source data.'},indent=2)+'\n')
print('forecast scores, intervals, sign-flips and BH/BY verified')

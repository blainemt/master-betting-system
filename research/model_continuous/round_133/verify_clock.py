#!/usr/bin/env python3
"""Independent vectorized check of saved Fox-cell totals, losses and bootstrap."""
import json, random
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous/round_133')
d=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz', usecols=['gid','market','current','p_ignore','p_clock','y'],dtype={'gid':str})
d=d[(d.current==0)&(d.p_ignore>=.8)].copy()
p=d.p_clock.to_numpy(); q=d.p_ignore.to_numpy(); y=d.y.to_numpy()
pc=np.clip(p,.001,.999); qc=np.clip(q,.001,.999)
d['db']=(p-y)**2-(q-y)**2
d['dl']=-np.log(np.where(y==1,pc,1-pc))+np.log(np.where(y==1,qc,1-qc))
saved=json.loads((root/'clock_cell.json').read_text()); rng=random.Random(133); check={}
for name in sorted(saved['groups']):
 g=d if name=='all' else d[d.market==name]
 a=g.groupby('gid',sort=False).agg(n=('y','size'),hits=('y','sum'),pc=('p_clock','sum'),pi=('p_ignore','sum'),db=('db','sum'),dl=('dl','sum')).to_numpy()
 n=len(g); count=len(a)
 idx=np.array([[rng.randrange(count) for _ in range(count)] for _ in range(2000)])
 sums=a[idx].sum(axis=1); b=np.sort(sums[:,4]/sums[:,0]); ll=np.sort(sums[:,5]/sums[:,0])
 actual={'n':n,'games':count,'hits':int(g.y.sum()),'mean_p_clock':float(g.p_clock.mean()),'mean_p_ignore':float(g.p_ignore.mean()),'brier_clock_minus_ignore':float(g.db.mean()),'ll_clock_minus_ignore':float(g.dl.mean()),'brier_95_game_bootstrap':[b[49],b[1949]],'ll_95_game_bootstrap':[ll[49],ll[1949]]}
 for k,v in actual.items(): assert np.allclose(v,saved['groups'][name][k],rtol=0,atol=1e-12),(name,k,v,saved['groups'][name][k])
 check[name]=actual
assert sum(x['n'] for k,x in check.items() if k!='all')==check['all']['n']
(root/'clock_verification.json').write_text(json.dumps({'method':'Independent pandas/numpy computation and bootstrap reproduction','groups':check},indent=2)+'\n')
print('All cell totals, losses, means and bootstrap endpoints independently matched.')

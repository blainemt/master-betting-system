#!/usr/bin/env python3
"""Independent vectorized recomputation of game sensitivity."""
import hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
p=Path('research/model_continuous/round_158/corrected_rows.csv.gz'); out=Path('research/model_continuous/round_166')
x=json.loads((out/'clock_games.json').read_text()); d=pd.read_csv(p,dtype={'gid':str,'pid':str})
assert hashlib.sha256(p.read_bytes()).hexdigest()==x['source_sha256']
assert 'ask' not in d and not d.duplicated(['gid','pid','market','bucket']).any()
y=d.y.to_numpy(); a=d.p_clock.to_numpy(); b=d.p_ignore.to_numpy()
d['brier']=(a-y)**2-(b-y)**2
ac=np.clip(a,.001,.999); bc=np.clip(b,.001,.999)
d['ll']=-(y*np.log(ac)+(1-y)*np.log1p(-ac))+(y*np.log(bc)+(1-y)*np.log1p(-bc))
g=d.groupby('gid').agg(n=('y','size'),brier=('brier','mean'),ll=('ll','mean'))
assert len(d)==x['n'] and len(g)==x['n_games'] and x['n_ask']==0
assert [int(g.n.min()),int(g.n.max())]==x['rows_per_game_range']
for m in ('brier','ll'):
 total=float((g.n*g[m]).sum()); loo=(total-g.n*g[m])/(len(d)-g.n)
 check={'snapshot_weighted':float(d[m].mean()),'equal_game_weighted':float(g[m].mean()),'game_favors_clock':int((g[m]<0).sum()),'game_favors_ignore':int((g[m]>0).sum()),'game_ties':int((g[m]==0).sum()),'leave_one_game_out_range':[float(loo.min()),float(loo.max())]}
 for k,v in check.items():
  assert np.allclose(v,x['metrics'][m][k],rtol=0,atol=1e-12),(m,k,v,x['metrics'][m][k])
for rec in x['games']:
 row=g.loc[rec['gid']]; assert rec['n']==int(row.n)
 for m in ('brier','ll'): assert abs(rec[m]-row[m])<1e-12
(out/'clock_verification.json').write_text(json.dumps({'verified':True,'source_sha256':x['source_sha256'],'n':len(d),'n_games':len(g),'n_ask':0,'tolerance':1e-12,'method':'Independent pandas/numpy row and game aggregation; verifies each game, metrics and leave-one-out extrema.'},indent=2)+'\n')
print('independent verification passed')

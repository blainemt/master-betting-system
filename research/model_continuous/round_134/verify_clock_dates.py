#!/usr/bin/env python3
"""Independent vectorized validation of date-level replay results."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous/round_134')
d=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',usecols=['date','gid','p_clock','p_ignore','y'],dtype={'gid':str})
y=d.y.to_numpy(); p=d.p_clock.to_numpy(); q=d.p_ignore.to_numpy()
d['brier']=(p-y)**2-(q-y)**2
p=np.clip(p,.001,.999); q=np.clip(q,.001,.999)
d['ll']=-(y*np.log(p)+(1-y)*np.log1p(-p))+(y*np.log(q)+(1-y)*np.log1p(-q))
g=d.groupby('date').agg(n=('y','size'),games=('gid','nunique'),brier=('brier','mean'),ll=('ll','mean'))
s=json.loads((root/'clock_dates.json').read_text())
assert len(d)==s['n'] and len(g)==s['dates']
for r in s['rows']:
 x=g.loc[r['date']]; assert x['n']==r['n'] and x['games']==r['games']; assert abs(x['brier']-r['brier_difference'])<1e-12 and abs(x['ll']-r['log_loss_difference'])<1e-12
for field,col in [('brier','brier'),('log_loss','ll')]:
 v=g[col]; c=s[field]; assert c['negative']==int((v<0).sum()) and c['zero']==int((v==0).sum()) and c['positive']==int((v>0).sum()) and abs(c['equal_date_mean']-v.mean())<1e-12
result={'method':'Independent pandas/numpy aggregation, all dates and both metrics checked','n':len(d),'dates':len(g),'games':int(d.gid.nunique()),'verified':True}
(root/'clock_date_verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

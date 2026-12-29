#!/usr/bin/env python3
"""Independent vectorized verification of the player aggregation."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous/round_135')
d=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',usecols=['gid','pid','date','p_clock','p_ignore','y'])
y=d.y.to_numpy(); c=d.p_clock.to_numpy(); i=d.p_ignore.to_numpy()
d['b']=(c-y)**2-(i-y)**2
c=np.clip(c,.001,.999); i=np.clip(i,.001,.999)
d['l']=(-y*np.log(c)-(1-y)*np.log1p(-c))-(-y*np.log(i)-(1-y)*np.log1p(-i))
g=d.groupby('pid',sort=True)[['b','l']].mean(); ref=json.loads((root/'clock_players.json').read_text())
assert len(d)==ref['rows'] and d.pid.nunique()==ref['players'] and d.gid.nunique()==ref['games'] and d.date.nunique()==ref['dates']
for col,key in [('b','brier'),('l','log_loss')]:
 v=g[col].to_numpy(); x=ref[key]
 for field,value in [('negative',(v<0).sum()),('zero',(v==0).sum()),('positive',(v>0).sum()),('equal_player_mean',v.mean()),('q25',np.quantile(v,.25)),('median',np.quantile(v,.5)),('q75',np.quantile(v,.75))]: assert abs(float(value)-x[field])<1e-12,(key,field,value,x[field])
r={'verified':True,'rows':len(d),'players':len(g),'games':int(d.gid.nunique()),'dates':int(d.date.nunique()),'method':'Independent pandas/numpy group means, signs, linear quantiles and probability losses.'}
(root/'clock_player_verification.json').write_text(json.dumps(r,indent=2)+'\n'); print(json.dumps(r,indent=2))

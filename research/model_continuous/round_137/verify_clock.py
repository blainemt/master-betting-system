#!/usr/bin/env python3
"""Independently recompute market losses and clustered bootstrap from replay rows."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous'); expected=json.loads((root/'round_137/clock_markets.json').read_text())
df=pd.read_csv(root/'round_125/live_clock_rows.csv.gz',dtype={'gid':str})
assert (len(df),df.gid.nunique(),df.date.nunique())==(expected['n'],expected['games'],expected['dates'])
rng=np.random.default_rng(expected['seed']); result={}
for market in sorted(df.market.unique()):
 x=df.loc[df.market==market].copy(); p=x.p_clock.to_numpy(); q=x.p_ignore.to_numpy(); y=x.y.to_numpy()
 x['db']=((p-y)**2-(q-y)**2); p=np.clip(p,.001,.999); q=np.clip(q,.001,.999)
 x['dl']=np.where(y==1,np.log(q/p),np.log((1-q)/(1-p)))
 by=x.groupby('gid',sort=True)[['db','dl']].sum(); n=x.groupby('gid',sort=True).size().to_numpy(); count=len(n)
 ix=rng.integers(0,count,size=(2000,count)); sums=by.to_numpy()[ix].sum(axis=1); denom=n[ix].sum(axis=1)
 ci=np.quantile(sums/denom[:,None],[.025,.975],axis=0)
 actual=expected['markets'][market]
 assert len(x)==actual['n'] and count==actual['games'] and int(y.sum())==actual['hits']
 assert abs(x.db.mean()-actual['brier_difference'])<1e-12 and abs(x.dl.mean()-actual['logloss_difference'])<1e-12
 assert np.allclose(ci[:,0],actual['brier_ci'],atol=1e-12,rtol=0) and np.allclose(ci[:,1],actual['logloss_ci'],atol=1e-12,rtol=0)
 result[market]={'counts_means_and_bootstrap_verified':True}
(root/'round_137/clock_verification.json').write_text(json.dumps({'source_rows':len(df),'games':int(df.gid.nunique()),'dates':int(df.date.nunique()),'markets':result},indent=2)+'\n')

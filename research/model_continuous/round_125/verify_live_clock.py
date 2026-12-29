#!/usr/bin/env python3
"""Independent vectorized arithmetic and prior-date audit of saved replay rows."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson
p=Path('research/model_continuous/round_125'); data=json.loads((p/'live_clock_results.json').read_text()); r=pd.read_csv(p/'live_clock_rows.csv.gz',dtype={'gid':str,'pid':str}); y=r.y.to_numpy(); mu=r.pregame_mean.to_numpy(); cur=r.current.to_numpy(); k=r.threshold.to_numpy(); rem=r.remaining.to_numpy()
pi=np.where(cur>=k,1.,poisson.sf(k-1,mu)/poisson.sf(cur-1,mu)); pc=np.where(cur>=k,1.,poisson.sf(k-cur-1,mu*rem/48)); assert np.max(abs(pi-r.p_ignore))<1e-9 and np.max(abs(pc-r.p_clock))<1e-9
assert len(r)==data['overall']['n'] and r.gid.nunique()==data['overall']['games'] and int(y.sum())==data['overall']['hits']; assert r.groupby(['gid','pid','market','bucket']).size().max()==1
bd=(pc-y)**2-(pi-y)**2
loss=lambda p: -y*np.log(np.clip(p,.001,.999))-(1-y)*np.log(1-np.clip(p,.001,.999))
ld=loss(pc)-loss(pi)
assert abs(bd.mean()-data['overall']['brier_clock_minus_ignore'])<1e-10 and abs(ld.mean()-data['overall']['ll_clock_minus_ignore'])<1e-10
assert len(r[r.bucket.eq('Q1')])==len(r[r.bucket.eq('Q4_last6')])
box=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','date','min','pts','reb','ast','tpm']].copy(); box['pid']=box.pid.astype(str); box=box.dropna(); box=box[box['min']>0]
samples=r.sample(n=200,random_state=125)
for x in samples.itertuples(index=False):
 hist=box[(box.pid==x.pid)&(box.date<x.date)]; assert len(hist)==x.prior_games
 cols=['pts','reb','ast'] if x.market=='pra' else [x.market]
 avg=hist[cols].to_numpy().sum()/len(hist); assert abs(avg-x.pregame_mean)<1e-9
assert data['n_ask']==0
result={'verified_rows':len(r),'verified_games':int(r.gid.nunique()),'independently_checked_prior_histories':len(samples),'checks':'Vectorized p formulas and paired losses; unique snapshot keys; independently reconstructed strictly earlier date rates on sampled histories; no native asks in cohort; snapshot event prefix and in-game timestamp custody are not independently authenticated.'}
(p/'live_clock_verification.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))

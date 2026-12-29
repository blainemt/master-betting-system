#!/usr/bin/env python3
"""Post-outcome descriptive sensitivity of previously scored replay by minutes."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous/round_143')
panel=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','date','min','pts','reb','ast','tpm']].copy()
panel['gid']=panel.gid.astype(str); panel['pid']=panel.pid.astype(str)
panel=panel.dropna(subset=['date','min','pts','reb','ast','tpm']); panel=panel[panel['min']>0].sort_values(['date','gid','pid'])
assert not panel.duplicated(['gid','pid']).any()
# Shift whole date batches so a same-day appearance cannot enter its prior.
daily=panel.groupby(['pid','date'],as_index=False).agg(day_minutes=('min','sum'),day_games=('min','size')).sort_values(['pid','date'])
g=daily.groupby('pid'); daily['prior_minutes']=g.day_minutes.cumsum()-daily.day_minutes; daily['prior_games']=g.day_games.cumsum()-daily.day_games
daily['prior_mean_min']=daily.prior_minutes/daily.prior_games.replace(0,np.nan)
panel=panel.merge(daily[['pid','date','prior_mean_min','prior_games']],on=['pid','date'],validate='many_to_one')
r=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',dtype={'gid':str,'pid':str})
r=r.merge(panel[['gid','pid','min','prior_mean_min','prior_games']],on=['gid','pid'],validate='many_to_one',suffixes=('','_panel'),how='left',indicator=True)
assert (r._merge=='both').all() and (r.prior_games==r.prior_games_panel).all() and (r.prior_mean_min>0).all()
r['group']=np.select([r['min']<=.5*r.prior_mean_min,r['min']<=1.5*r.prior_mean_min],['at_most_half','over_half_to_1_5'],'over_1_5')
y=r.y.to_numpy(); pc=r.p_clock.to_numpy(); pi=r.p_ignore.to_numpy()
r['bd']=(pc-y)**2-(pi-y)**2
pc=np.clip(pc,.001,.999); pi=np.clip(pi,.001,.999)
r['ld']=-y*np.log(pc)-(1-y)*np.log1p(-pc)+y*np.log(pi)+(1-y)*np.log1p(-pi)
def metrics(v):
 return {'n':len(v),'games':int(v.gid.nunique()),'players':int(v.pid.nunique()),'hits':int(v.y.sum()),'mean_final_minutes':float(v['min'].mean()),'mean_prior_minutes':float(v.prior_mean_min.mean()),'brier_clock_minus_ignore':float(v.bd.mean()),'ll_clock_minus_ignore':float(v.ld.mean())}
out={'method':'Post-outcome final minutes vs all earlier date-batched positive-minute appearances; same feature-panel and sample as round 125.','n_ask':0,'all':metrics(r),'groups':{x:metrics(r[r.group==x]) for x in ('at_most_half','over_half_to_1_5','over_1_5')}}
for key in ('n','hits'):
 assert sum(v[key] for v in out['groups'].values())==out['all'][key]
for key in ('brier_clock_minus_ignore','ll_clock_minus_ignore'):
 assert abs(sum(v['n']*v[key] for v in out['groups'].values())/out['all']['n']-out['all'][key])<1e-12
 assert abs(json.loads(Path('research/model_continuous/round_125/live_clock_results.json').read_text())['overall'][key]-out['all'][key])<1e-10
(root/'minutes_audit.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))

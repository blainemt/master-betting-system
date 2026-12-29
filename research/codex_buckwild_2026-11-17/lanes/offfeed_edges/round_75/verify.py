"""Independently reconstruct player-only baseline and sample exclusions."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
p=pd.concat([pd.read_csv(P.parent/'round_73/players.csv.gz',dtype={'game_id':str,'player_id':str}),pd.read_csv(P.parent/'round_74/extra_players.csv.gz',dtype={'game_id':str,'player_id':str})],ignore_index=True)
def time_positive(x):
 try:
  a,b=str(x).split(':');return int(a)*60+int(b)>0
 except (ValueError,TypeError):return False
p=p[p.role.isin(['forwards','defense']) & p.toi.map(time_positive)].sort_values(['player_id','date','game_id']).copy()
# A double appearance on the same day would require date-grouped lags.
assert not p.duplicated(['player_id','date']).any()
p['prior_n']=p.groupby('player_id').cumcount()
p['prior_shots']=p.groupby('player_id')['sog'].cumsum()-p.sog
rows=[]
for year in (2024,2025):
 h=x[(x.season<year)&(x.side=='home')].groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team').rename(columns={'team':'arena','venue':'mode'})[['arena','mode']]
 a=x[(x.season==year)&(x.side=='away')][['gid','arena','venue']].merge(h,on='arena',how='left')
 a=a[a.venue.eq(a['mode'])].rename(columns={'gid':'game_id','venue':'train_venue'})
 d=p[(p.season==year)&(p.home==0)&(p.prior_n>=3)].merge(a,on='game_id',how='inner')
 d=d[d.venue.eq(d.train_venue)]
 for k in (2,3):
  y=(d.sog>=k).to_numpy().astype(float);q=np.clip(poisson.sf(k-1,(d.prior_shots+3.6)/(d.prior_n+2)),.005,.995)
  loss=float(np.mean(-(y*np.log(q)+(1-y)*np.log1p(-q))))
  c=np.clip(q/(q+(1-q)*np.exp(.25)),.005,.995)
  closs=float(np.mean(-(y*np.log(c)+(1-y)*np.log1p(-c))))
  rows.append({'year':year,'threshold':k,'n':len(d),'games':int(d.game_id.nunique()),'baseline_ll':loss,'challenger_ll':closs,'baseline_mean':float(np.mean(q))})
ref=json.loads((P/'results.json').read_text())['rows']
for a,b in zip(rows,ref):
 assert a['n']==b['n'] and a['games']==b['games'] and abs(a['baseline_ll']-b['baseline_ll'])<1e-12 and abs(a['baseline_mean']-b['baseline_mean'])<1e-12 and abs(a['challenger_ll']-b['challenger_ll'])<1e-12
out={'matched':True,'rows':rows,'scope':'Reconstructs player-only baseline and eligibility independently; including challenger; not raw responses or bootstrap.'}
(P/'baseline_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))

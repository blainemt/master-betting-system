"""Independently reconstruct test scores using grouped prior-date sums and saved index."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
p=Path(__file__).resolve().parent
x=pd.read_csv(p.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str}); assert x.season.between(2021,2025).all()
f=pd.read_csv(p/'rink_hits_index.csv'); saved=json.loads((p/'results.json').read_text()); checks=[]
for year in (2024,2025):
 a=x[(x.season==year)&(x.side=='away')].copy(); prior=x[(x.season<year)&(x.side=='home')].copy()
 mode=(prior.groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team').rename(columns={'team':'arena','venue':'modal'})[['arena','modal']])
 bydate=a.groupby(['team','game_date'],as_index=False).agg(day_games=('gid','count'),day_hits=('hits','sum')).sort_values(['team','game_date'])
 bydate['past_games']=bydate.groupby('team').day_games.cumsum()-bydate.day_games
 bydate['past_hits']=bydate.groupby('team').day_hits.cumsum()-bydate.day_hits
 a=a.merge(bydate,on=['team','game_date'],validate='many_to_one').merge(mode,on='arena',validate='many_to_one').merge(f[f.evaluation_season==year][['arena','multiplier']],on='arena',validate='many_to_one')
 a=a[a.venue==a.modal];mu=(200+a.past_hits.to_numpy())/(10+a.past_games.to_numpy())
 for threshold in (20,30):
  y=(a.hits.to_numpy()>=threshold).astype(int); b=np.clip(poisson.sf(threshold-1,mu),.005,.995)
  for direction in ('positive','reverse'):
   mult=a.multiplier.to_numpy(); q=np.clip(poisson.sf(threshold-1,mu*(mult if direction=='positive' else 1/mult)),.005,.995)
   ll=lambda z:float(np.mean(-y*np.log(z)-(1-y)*np.log1p(-z)))
   r=next(z for z in saved['rows'] if z['year']==year and z['threshold']==threshold and z['direction']==direction)
   assert len(a)==r['n'] and abs(ll(b)-r['baseline_ll'])<1e-10 and abs(ll(q)-r['challenger_ll'])<1e-7
   checks.append({'year':year,'threshold':threshold,'direction':direction,'n':len(a),'baseline_ll':ll(b),'challenger_ll':ll(q)})
(p/'verification.json').write_text(json.dumps({'scope':'independent prior-date accumulation and loss only; saved rink index, source and intervals not independently authenticated','checks':checks},indent=2)+'\n')
print('Verified all eight replay scores and game counts')

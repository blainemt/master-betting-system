"""Independently reconstruct same-day-safe rates and losses using saved index."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
x=x[(x.neutral_site_verified==0)&x.blocks.notna()&x.opp_attempts.notna()&x.attempts.notna()&(x.opp_attempts>0)&(x.attempts>0)].copy()
checks=[]
for year in (2024,2025):
 ev=x[x.season==year].copy(); day=ev.groupby(['team','game_date'],as_index=False).agg(n=('gid','size'),b=('blocks','sum'),o=('opp_attempts','sum'),a=('attempts','sum')).sort_values(['team','game_date'])
 for col in ['n','b','o','a']:day['prev_'+col]=day.groupby('team')[col].cumsum()-day[col]
 ev=ev.merge(day[['team','game_date','prev_n','prev_b','prev_o','prev_a']],on=['team','game_date'],validate='many_to_one')
 away=ev[ev.side=='away']; home=ev[ev.side=='home'][['gid','prev_n','prev_a']].rename(columns={'prev_n':'home_n','prev_a':'home_a'})
 away=away.merge(home,on='gid',validate='one_to_one')
 train=x[x.season<year]; modes=(train[train.side=='home'].groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team')[['team','venue']].rename(columns={'team':'arena','venue':'modal'}))
 away=away.merge(modes,on='arena',validate='many_to_one'); away=away[away.venue==away.modal]
 index=pd.read_csv(P/'rink_blocks_index.csv'); index=index[index.evaluation_season==year][['arena','factor']]
 away=away.merge(index,on='arena',validate='many_to_one')
 for ver,prior in [('v1',3000),('v2',550)]:
  saved=json.loads((P/('results.json' if ver=='v1' else 'results_v2.json')).read_text())['rows']
  mu=(150+away.prev_b)/(prior+away.prev_o)*(550+away.home_a)/(10+away.home_n)
  for k in (10,20):
   y=(away.blocks>=k).to_numpy().astype(float); loss=lambda p:np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))
   for direction in ('positive','reverse'):
    q=mu*away.factor if direction=='positive' else mu/away.factor
    val=float(loss(np.clip(poisson.sf(k-1,q),.005,.995)))
    target=next(z for z in saved if z['year']==year and z['threshold']==k and z['direction']==direction)
    err=abs(val-target['challenger_ll']); assert len(away)==target['n'] and err<1e-7
    checks.append({'year':year,'version':ver,'threshold':k,'direction':direction,'n':len(away),'absolute_ll_error':err})
(P/'verification.json').write_text(json.dumps({'checks':checks,'note':'Reconstructs scoring and chronology from saved rink index; does not independently verify the index or source.'},indent=2)+'\n')
print('Reproduced',len(checks),'losses; max absolute difference',max(x['absolute_ll_error'] for x in checks))

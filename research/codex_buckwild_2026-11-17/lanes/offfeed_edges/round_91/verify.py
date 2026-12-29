"""Independently rebuild later-season player and opponent features by date aggregates."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
sources=[P.parent/'round_73/players.csv.gz',P.parent/'round_74/extra_players.csv.gz']
d=pd.concat([pd.read_csv(p,dtype={'game_id':str,'player_id':str,'team_id':str,'opponent_id':str}) for p in sources],ignore_index=True)
assert d.season.between(2021,2025).all() and not d.duplicated(['game_id','player_id']).any()
t=d.groupby(['game_id','team_id','opponent_id','date'],as_index=False).agg(sog=('sog','sum'))
a=t.merge(t,left_on=['game_id','team_id','opponent_id','date'],right_on=['game_id','opponent_id','team_id','date'],validate='one_to_one',suffixes=('','_allowed'))
assert len(a)==len(t) and a.groupby('game_id').size().eq(2).all()
t=a[['game_id','team_id','date','sog_allowed']].sort_values(['team_id','date','game_id'])
td=t.groupby(['team_id','date'],as_index=False).agg(games=('game_id','size'),allowed=('sog_allowed','sum')).sort_values(['team_id','date'])
td['prior_games']=td.groupby('team_id').games.cumsum()-td.games;td['prior_allowed']=td.groupby('team_id').allowed.cumsum()-td.allowed
sk=d[d.role.isin(['forwards','defense'])].copy()
pdys=sk.groupby(['player_id','date'],as_index=False).agg(appearances=('game_id','size'),shots=('sog','sum')).sort_values(['player_id','date'])
pdys['prior_appearances']=pdys.groupby('player_id').appearances.cumsum()-pdys.appearances;pdys['prior_shots']=pdys.groupby('player_id').shots.cumsum()-pdys.shots
x=sk.merge(pdys[['player_id','date','prior_appearances','prior_shots']],on=['player_id','date'],validate='many_to_one').merge(td[['team_id','date','prior_games','prior_allowed']],left_on=['opponent_id','date'],right_on=['team_id','date'],validate='many_to_one')
x=x[(x.season==2025)&(x.prior_appearances>=3)&(x.prior_games>=5)]
mu=(x.prior_shots+3.6)/(x.prior_appearances+2);fac=(300+x.prior_allowed)/(10+x.prior_games)/30
loss=lambda y,p:-y*np.log(p)-(1-y)*np.log1p(-p)
orig=json.loads((P/'results.json').read_text());checks=[]
for k in (2,3):
 y=(x.sog.to_numpy()>=k).astype(int);p=np.clip(poisson.sf(k-1,mu),.005,.995)
 for name,m in [('same',mu*fac),('reverse',mu/fac)]:
  q=np.clip(poisson.sf(k-1,m),.005,.995);gain=float((loss(y,p)-loss(y,q)).mean());r=next(v for v in orig['rows'] if v['season']==2025 and v['floor']==k and v['sign']==name)
  checks.append({'floor':k,'sign':name,'n':len(x),'games':int(x.game_id.nunique()),'gain':gain,'matches':len(x)==r['n'] and x.game_id.nunique()==r['games'] and abs(gain-r['gain'])<1e-12})
out={'checks':checks,'all_pass':all(c['matches'] for c in checks),'scope':'2025-26 point estimates and counts via separate date-aggregate implementation; same source, does not independently validate source, bootstrap, roster eligibility or economics'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
assert out['all_pass']

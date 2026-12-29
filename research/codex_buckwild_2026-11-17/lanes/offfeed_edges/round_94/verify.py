"""Independent vectorized point-score reconstruction from the same small input files."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json,numpy as np,pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
cols={'game_id':str,'player_id':str,'team_id':str,'opponent_id':str}
d=pd.concat([pd.read_csv(P.parent/'round_73/players.csv.gz',dtype=cols),pd.read_csv(P.parent/'round_74/extra_players.csv.gz',dtype=cols)],ignore_index=True)
assert d.season.between(2021,2025).all()
assert not d.duplicated(['game_id','player_id']).any()
assert not d[d.role.isin(['forwards','defense'])].duplicated(['date','player_id']).any(), 'Date batching requires explicit handling of same-day duplicate player appearances'
d=d[d.role.isin(['forwards','defense'])].sort_values(['player_id','date','game_id']).copy()
g=d.groupby('player_id'); d['n']=g.cumcount(); d['s']=g.sog.cumsum()-d.sog
d=d[(d.n>=3)&(d.home==0)].copy();d['mu']=(d.s+3.6)/(d.n+2)
r=json.loads((P/'results.json').read_text());out=[]
for season in (2024,2025):
 t=d[d.season.between(season-3,season-1)]
 cells=t.groupby(['team_id','venue'],as_index=False).agg(s=('sog','sum'),m=('mu','sum'))
 team=cells.groupby('team_id',as_index=False).agg(st=('s','sum'),mt=('m','sum'))
 cells=cells.merge(team,on='team_id'); cells['other']=cells.mt-cells.m
 cells=cells[cells.other>=40].copy();cells['ex']=cells.m*(cells.st-cells.s+100)/(cells.other+100)
 rink=cells.groupby('venue',as_index=False).agg(s=('s','sum'),ex=('ex','sum')); rink=rink[rink.ex>=40].copy();rink['f']=(rink.s+100)/(rink.ex+100)
 x=d[d.season==season].merge(rink[['venue','f']],on='venue',how='inner')
 for floor in (2,3):
  y=(x.sog.to_numpy()>=floor).astype(int); p=np.clip(poisson.sf(floor-1,x.mu),.005,.995)
  for sign in ('same','reverse'):
   q=np.clip(poisson.sf(floor-1,x.mu*(x.f if sign=='same' else 1/x.f)),.005,.995)
   gain=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p)+y*np.log(q)+(1-y)*np.log1p(-q)))
   ref=next(z for z in r['rows'] if z['season']==season and z['floor']==floor and z['sign']==sign)
   assert len(x)==ref['n'] and x.game_id.nunique()==ref['games'] and abs(gain-ref['gain'])<1e-12
   out.append({'season':season,'floor':floor,'sign':sign,'n':len(x),'gain':gain,'matched':True})
(P/'verification.json').write_text(json.dumps({'scope':'Same inputs; point counts and loss gains only, not source provenance, bootstrap or causal interpretation','matches':out},indent=2)+'\n')
print('Reconstructed eight n, game counts, and loss gains successfully.')

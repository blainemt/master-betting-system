"""Fixed round-94 player-shots replay; no sealed or live-season data."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
from collections import defaultdict
import hashlib,json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
sources=[P.parent/'round_73/players.csv.gz',P.parent/'round_74/extra_players.csv.gz']
d=pd.concat([pd.read_csv(p,dtype={'game_id':str,'player_id':str,'team_id':str,'opponent_id':str}) for p in sources],ignore_index=True)
assert d.season.between(2021,2025).all() and not d.duplicated(['game_id','player_id']).any()
assert d.sog.notna().all() and (d.sog>=0).all()
valid=[]; bad=[]
for gid,g in d.groupby('game_id',sort=False):
 teams=g.team_id.unique()
 if len(teams)!=2 or g.date.nunique()!=1 or g.season.nunique()!=1 or g.venue.nunique()!=1 or set(g.home.unique())!={0,1}:bad.append(gid);continue
 a,b=teams
 if set(g[g.team_id==a].opponent_id)!={b} or set(g[g.team_id==b].opponent_id)!={a} or any(g.groupby('team_id').home.nunique()!=1):bad.append(gid);continue
 valid.append(gid)
d=d[d.game_id.isin(valid)&d.role.isin(['forwards','defense'])].copy();d.date=pd.to_datetime(d.date)
history=defaultdict(lambda:[0,0]); rows=[]
for date,day in d.groupby('date',sort=True):
 for r in day.itertuples(index=False):
  n,s=history[r.player_id]
  if n>=3 and r.home==0: rows.append((r.season,r.game_id,r.venue,r.team_id,r.player_id,int(r.sog),(s+3.6)/(n+2)))
 for r in day.itertuples(index=False):
  history[r.player_id][0]+=1;history[r.player_id][1]+=int(r.sog)
a=pd.DataFrame(rows,columns=['season','gid','venue','team','player','shots','mu'])
assert not a.duplicated(['gid','player']).any()
frames=[]; factors={}
for season in (2024,2025):
 train=a[(a.season>=season-3)&(a.season<season)].copy()
 team=train.groupby('team')[['shots','mu']].sum();tv=train.groupby(['team','venue'])[['shots','mu']].sum()
 x=tv.join(team, on='team',rsuffix='_team');x['other_shots']=x.shots_team-x.shots;x['other_mu']=x.mu_team-x.mu
 x=x[x.other_mu>=40].copy();x['expected']=x.mu*(x.other_shots+100)/(x.other_mu+100)
 arena=x.groupby('venue')[['shots','expected']].sum();arena=arena[arena.expected>=40].copy();arena['factor']=(arena.shots+100)/(arena.expected+100)
 factors[str(season)]={'training_away_rows':len(train),'eligible_team_venue_cells':len(x),'eligible_venues':len(arena)}
 target=a[a.season==season].join(arena[['factor']],on='venue',how='inner').copy();frames.append(target)
rng=np.random.default_rng(940094);result=[]
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
for season, x in zip((2024,2025),frames):
 groups,ix=np.unique(x.gid,return_inverse=True); counts=np.bincount(ix)
 if len(groups)==0:continue
 bs=rng.integers(0,len(groups),(5000,len(groups)))
 for floor in (2,3):
  y=(x.shots.to_numpy()>=floor).astype(int);p=np.clip(poisson.sf(floor-1,x.mu.to_numpy()),.005,.995)
  for sign in ('same','reverse'):
   mu=x.mu.to_numpy()*(x.factor.to_numpy() if sign=='same' else 1/x.factor.to_numpy())
   q=np.clip(poisson.sf(floor-1,mu),.005,.995);delta=loss(y,p)-loss(y,q)
   sums=np.bincount(ix,weights=delta);boot=sums[bs].sum(axis=1)/counts[bs].sum(axis=1);point=float(delta.mean())
   result.append(dict(season=season,floor=floor,sign=sign,n=len(x),games=len(groups),venues=x.venue.nunique(),hit=float(y.mean()),baseline_p=float(p.mean()),challenger_p=float(q.mean()),baseline_ll=float(loss(y,p).mean()),challenger_ll=float(loss(y,q).mean()),baseline_brier=float(((y-p)**2).mean()),challenger_brier=float(((y-q)**2).mean()),gain=point,ci95=np.quantile(boot,[.025,.975]).tolist(),p=float((1+(np.abs(boot-point)>=abs(point)).sum())/5001)))
assert len(result)==8
pvals=np.array([r['p'] for r in result]+[1.]*4);order=np.argsort(pvals);sp=pvals[order]
for label,mult in [('bh',1.),('by',sum(1/i for i in range(1,13)))]:
 adj=np.minimum(1,np.minimum.accumulate((sp*12*mult/np.arange(1,13))[::-1])[::-1]);cor=np.empty(12);cor[order]=adj
 for row,q in zip(result,cor):row[label]=float(q)
out={'prereg_commit':'e019d8477','sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},'valid_games':len(valid),'excluded_invalid_games':len(bad),'factors_coverage':factors,'tests_run':8,'unavailable_economic_tests':4,'family':12,'bootstrap_replicates':5000,'seed':940094,'rows':result,'economic':'NEEDS_FORWARD_DATA'}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for r in result:print(r['season'],r['floor'],r['sign'],'n',r['n'],'games',r['games'],'venues',r['venues'],'gain',round(r['gain'],7),'CI',list(np.round(r['ci95'],7)),'BH',round(r['bh'],4),'BY',round(r['by'],4))

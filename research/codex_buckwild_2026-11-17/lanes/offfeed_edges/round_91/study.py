"""Round 91 fixed historical opponent-opportunity replay; no live or sealed data."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
from collections import defaultdict
import hashlib,json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
sources=[P.parent/'round_73/players.csv.gz',P.parent/'round_74/extra_players.csv.gz']
d=pd.concat([pd.read_csv(p,dtype={'game_id':str,'player_id':str,'team_id':str,'opponent_id':str}) for p in sources],ignore_index=True)
assert d.season.between(2021,2025).all()
assert not d.duplicated(['game_id','player_id']).any()
assert d.sog.notna().all() and (d.sog>=0).all()
valid=[];bad=[]
for gid,g in d.groupby('game_id',sort=False):
 teams=g.team_id.unique()
 if len(teams)!=2 or g.date.nunique()!=1 or g.season.nunique()!=1:bad.append(gid);continue
 a,b=teams
 if set(g[g.team_id==a].opponent_id)!={b} or set(g[g.team_id==b].opponent_id)!={a}:bad.append(gid);continue
 valid.append(gid)
d=d[d.game_id.isin(valid)].copy();d['date']=pd.to_datetime(d.date)
shots=defaultdict(lambda:[0,0]);allowed=defaultdict(lambda:[0,0]);rows=[]
for date,day in d.groupby('date',sort=True):
 for gid,g in day.groupby('game_id',sort=False):
  for r in g.itertuples(index=False):
   if r.role not in ('forwards','defense'):continue
   pc,ps=shots[r.player_id];oc,osum=allowed[r.opponent_id]
   if r.season not in (2024,2025) or pc<3 or oc<5:continue
   mu=(ps+3.6)/(pc+2);factor=(300+osum)/(10+oc)/30
   rows.append([r.season,gid,str(date.date()),r.player_id,int(r.sog),mu,mu*factor,mu/factor])
 for gid,g in day.groupby('game_id',sort=False):
  totals=g.groupby('team_id').sog.sum().to_dict()
  for team,q in g.groupby('team_id'):
   opponent=q.opponent_id.iloc[0];allowed[team][0]+=1;allowed[team][1]+=int(totals[opponent])
  for r in g.itertuples(index=False):
   if r.role in ('forwards','defense'):
    shots[r.player_id][0]+=1;shots[r.player_id][1]+=int(r.sog)
a=pd.DataFrame(rows,columns=['season','gid','date','player','shots','base','same','reverse'])
assert not a.duplicated(['gid','player']).any()
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
rng=np.random.default_rng(910091);result=[]
for season in (2024,2025):
 x=a[a.season==season];groups,ix=np.unique(x.gid,return_inverse=True);counts=np.bincount(ix);bs=rng.integers(0,len(groups),(5000,len(groups)))
 for floor in (2,3):
  y=(x.shots.to_numpy()>=floor).astype(int);p=np.clip(poisson.sf(floor-1,x.base.to_numpy()),.005,.995)
  for sign in ('same','reverse'):
   q=np.clip(poisson.sf(floor-1,x[sign].to_numpy()),.005,.995);delta=loss(y,p)-loss(y,q)
   sums=np.bincount(ix,weights=delta); boot=sums[bs].sum(axis=1)/counts[bs].sum(axis=1);point=float(delta.mean())
   pv=float((1+(np.abs(boot-point)>=abs(point)).sum())/5001)
   result.append(dict(season=season,floor=floor,sign=sign,n=len(x),games=len(groups),hit=float(y.mean()),baseline_p=float(p.mean()),challenger_p=float(q.mean()),baseline_ll=float(loss(y,p).mean()),challenger_ll=float(loss(y,q).mean()),baseline_brier=float(((y-p)**2).mean()),challenger_brier=float(((y-q)**2).mean()),gain=point,ci95=np.quantile(boot,[.025,.975]).tolist(),p=pv))
pvals=np.array([r['p'] for r in result]+[1.]*4);order=np.argsort(pvals);sortedp=pvals[order]
for label,mult in [('bh',1.),('by',sum(1/i for i in range(1,13)))]:
 adj=np.minimum(1,np.minimum.accumulate((sortedp*12*mult/np.arange(1,13))[::-1])[::-1]);corrected=np.empty(12);corrected[order]=adj
 for r,q in zip(result,corrected):r[label]=float(q)
out={'prereg_commit':'75460f018','sources_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},'valid_games':len(valid),'excluded_invalid_games':len(bad),'predictive_tests_run':8,'unavailable_economic_tests':4,'family':12,'bootstrap_replicates':5000,'seed':910091,'rows':result,'economic':'NEEDS_FORWARD_DATA'}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for r in result:print(r['season'],r['floor'],r['sign'],'n',r['n'],'games',r['games'],'gain',round(r['gain'],6),'CI',list(np.round(r['ci95'],6)),'BY',round(r['by'],4))

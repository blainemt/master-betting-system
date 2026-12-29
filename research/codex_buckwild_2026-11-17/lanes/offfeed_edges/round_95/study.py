"""Fixed historical player-hits/blocks replay, excludes current season."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
from collections import defaultdict
import json,hashlib
import numpy as np,pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
src=P/'players_hits_blocks.csv.gz'
d=pd.read_csv(src,dtype={'game_id':str,'player_id':str,'team_id':str,'opponent_id':str})
assert d.season.between(2021,2025).all() and not d.duplicated(['game_id','player_id']).any()
assert d.hits.ge(0).all() and d.blockedShots.ge(0).all()
history=defaultdict(lambda:[0,0,0]);rows=[]
for date,day in d.groupby('date',sort=True):
 for r in day.itertuples(index=False):
  n,h,b=history[r.player_id]
  if n>=3 and r.home==0:rows.append((r.season,r.game_id,r.venue,r.team_id,r.player_id,r.hits,r.blockedShots,(h+2)/(n+2),(b+2)/(n+2)))
 for r in day.itertuples(index=False):
  x=history[r.player_id];x[0]+=1;x[1]+=r.hits;x[2]+=r.blockedShots
a=pd.DataFrame(rows,columns=['season','gid','venue','team','player','hits','blockedShots','mu_hits','mu_blockedShots'])
rng=np.random.default_rng(950095);results=[];coverage=[]
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
for stat in ('hits','blockedShots'):
 for season in (2024,2025):
  train=a[a.season.between(season-3,season-1)].copy();train['obs']=train[stat];train['mu']=train['mu_'+stat]
  team=train.groupby('team')[['obs','mu']].sum();tv=train.groupby(['team','venue'])[['obs','mu']].sum()
  x=tv.join(team,on='team',rsuffix='_team');x['other_obs']=x.obs_team-x.obs;x['other_mu']=x.mu_team-x.mu
  x=x[x.other_mu>=40].copy();x['expected']=x.mu*(x.other_obs+100)/(x.other_mu+100)
  venue=x.groupby('venue')[['obs','expected']].sum();venue=venue[venue.expected>=40].copy();venue['factor']=(venue.obs+100)/(venue.expected+100)
  target=a[a.season==season].join(venue[['factor']],on='venue',how='inner').copy();coverage.append({'stat':stat,'season':season,'venues':len(venue),'target_rows':len(target),'games':int(target.gid.nunique())})
  if target.empty:continue
  groups,ix=np.unique(target.gid,return_inverse=True);cnt=np.bincount(ix);bs=rng.integers(0,len(groups),(5000,len(groups)))
  for floor in (1,2):
   y=(target[stat].to_numpy()>=floor).astype(int);mu=target['mu_'+stat].to_numpy();p=np.clip(poisson.sf(floor-1,mu),.005,.995)
   for direction in ('same','reverse'):
    factor=target.factor.to_numpy();q=np.clip(poisson.sf(floor-1,mu*(factor if direction=='same' else 1/factor)),.005,.995)
    delta=loss(y,p)-loss(y,q);sums=np.bincount(ix,weights=delta);boot=sums[bs].sum(axis=1)/cnt[bs].sum(axis=1);point=float(delta.mean())
    results.append({'stat':stat,'season':season,'floor':floor,'direction':direction,'n':len(y),'games':len(groups),'venues':int(target.venue.nunique()),'hit':float(y.mean()),'baseline_p':float(p.mean()),'adjusted_p':float(q.mean()),'baseline_ll':float(loss(y,p).mean()),'adjusted_ll':float(loss(y,q).mean()),'baseline_brier':float(((y-p)**2).mean()),'adjusted_brier':float(((y-q)**2).mean()),'gain':point,'ci95':np.quantile(boot,[.025,.975]).tolist(),'p':float((1+(np.abs(boot-point)>=abs(point)).sum())/5001)})
pvals=np.array([r['p'] for r in results]+[1.]*(24-len(results)));order=np.argsort(pvals);sp=pvals[order]
for label,mult in [('bh',1.),('by',sum(1/i for i in range(1,25)))]:
 adj=np.minimum(1,np.minimum.accumulate((sp*24*mult/np.arange(1,25))[::-1])[::-1]);back=np.empty(24);back[order]=adj
 for row,q in zip(results,back):row[label]=float(q)
out={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'coverage':coverage,'tests_run':len(results),'family':24,'unavailable_or_uncomputed':24-len(results),'seed':950095,'bootstrap_replicates':5000,'rows':results}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for r in results:print(r['stat'],r['season'],r['floor'],r['direction'],r['n'],r['games'],round(r['gain'],6),[round(v,6) for v in r['ci95']],round(r['by'],4))

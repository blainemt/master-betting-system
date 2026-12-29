"""Independent reconstruction of point estimates; does not audit official source or bootstrap."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import pandas as pd,numpy as np,json
from scipy.stats import poisson
P=Path(__file__).resolve().parent
d=pd.read_csv(P/'players_hits_blocks.csv.gz',dtype={'game_id':str,'player_id':str,'team_id':str,'opponent_id':str})
d=d.sort_values(['date','game_id','player_id']).copy()
assert not d.duplicated(['date','player_id']).any()
g=d.groupby('player_id',sort=False);d['n']=g.cumcount()
for st in ('hits','blockedShots'):
 d['mu_'+st]=(g[st].cumsum()-d[st]+2)/(d.n+2)
a=d[(d.home==0)&(d.n>=3)].copy();res=json.loads((P/'results.json').read_text());checks=[]
for r in res['rows']:
 stat=r['stat'];season=r['season'];col='mu_'+stat
 tr=a[a.season.between(season-3,season-1)];factors={}
 for venue,v in tr.groupby('venue'):
  obs=0.;exp=0.
  for team,t in v.groupby('team_id'):
   other=tr[(tr.team_id==team)&(tr.venue!=venue)];other_mu=other[col].sum()
   if other_mu>=40:
    exp+=t[col].sum()*(other[stat].sum()+100)/(other_mu+100);obs+=t[stat].sum()
  if exp>=40:factors[venue]=(obs+100)/(exp+100)
 target=a[(a.season==season)&a.venue.isin(factors)].copy()
 mu=target[col].to_numpy();factor=target.venue.map(factors).to_numpy();y=(target[stat].to_numpy()>=r['floor']).astype(int)
 p=np.clip(poisson.sf(r['floor']-1,mu),.005,.995);q=np.clip(poisson.sf(r['floor']-1,mu*(factor if r['direction']=='same' else 1/factor)),.005,.995)
 ll=lambda z:np.mean(-y*np.log(z)-(1-y)*np.log1p(-z))
 gain=float(ll(p)-ll(q));ok=len(target)==r['n'] and target.game_id.nunique()==r['games'] and abs(gain-r['gain'])<1e-12
 checks.append({'stat':stat,'season':season,'floor':r['floor'],'direction':r['direction'],'n':len(target),'gain':gain,'matched':bool(ok)})
out={'passed':all(c['matched'] for c in checks),'comparisons':len(checks),'checks':checks,'scope':'Independent arithmetic reconstruction from same input; no source, bootstrap, causal or market audit.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print('passed',out['passed'],'comparisons',len(checks));assert out['passed']

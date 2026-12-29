"""Prior-date-only player-shot replay, fixed by PREREG.md."""
from pathlib import Path
from collections import defaultdict, Counter
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
assert x.season.between(2021,2025).all()
p=pd.concat([pd.read_csv(P.parent/'round_73/players.csv.gz',dtype={'game_id':str,'player_id':str}), pd.read_csv(P.parent/'round_74/extra_players.csv.gz',dtype={'game_id':str,'player_id':str})],ignore_index=True)
assert p.season.between(2021,2025).all() and not p.duplicated(['game_id','player_id']).any()
def active(s):
 try:
  a,b=str(s).split(':');return int(a)*60+int(b)>0
 except (ValueError,TypeError):return False
p=p[p.role.isin(['forwards','defense']) & p.toi.map(active)].sort_values(['date','game_id','player_id'])
results=[];exclusions={}; rng=np.random.default_rng(750075)
for year in (2024,2025):
 train=x[x.season<year].copy()
 modes=(train[train.side=='home'].groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team')[['team','venue']].rename(columns={'team':'arena','venue':'modal'}))
 a=train[train.side=='away'].merge(modes,on='arena',how='left',validate='many_to_one');a=a[a.venue==a.modal].copy()
 tt=a.groupby(['season','team'])[['sog','attempts']].transform('sum'); aa=a.groupby(['season','team','arena'])[['sog','attempts']].transform('sum');den=tt.attempts-aa.attempts;num=tt.sog-aa.sog;valid=(den>0)&(a.attempts>0)
 a=a.loc[valid].copy();a['expected']=a.attempts*num[valid]/den[valid];agg=a.groupby('arena')[['sog','expected']].sum();agg=agg[agg.expected>0];raw=agg.sog/agg.expected-1;raw-=np.average(raw,weights=agg.expected);noise=1/agg.expected;signal=max(float(raw.var(ddof=1)-noise.mean()),0.);factors=raw*signal/(signal+noise) if signal>0 else raw*0
 # Only game identity and its venue are used; current-year shots never feed factors.
 ident=(x[(x.season==year)&(x.side=='away')][['gid','venue','arena']].merge(modes,on='arena',how='left',validate='many_to_one').set_index('gid').to_dict('index'))
 prev=defaultdict(lambda:[0,0]);rows=[];ex=Counter()
 for day,group in p.groupby('date',sort=True):
  for r in group.itertuples(index=False):
   if r.season!=year or r.home!=0:continue
   info=ident.get(r.game_id)
   if info is None:ex['unmatched_game']+=1;continue
   if info['venue']!=r.venue or info['modal']!=r.venue:ex['venue_mismatch']+=1;continue
   factor=factors.get(info['arena'])
   if factor is None or not np.isfinite(factor):ex['missing_factor']+=1;continue
   n,s=prev[r.player_id]
   if n<3:ex['fewer_than_3_prior']+=1;continue
   mu=(s+3.6)/(n+2)
   rows.append((r.game_id,r.player_id,r.sog,mu,float(factor)))
  for r in group.itertuples(index=False):
   prev[r.player_id][0]+=1;prev[r.player_id][1]+=int(r.sog)
 exclusions[str(year)]=dict(ex)
 d=pd.DataFrame(rows,columns=['game','player','sog','mu','factor'])
 for k in (2,3):
  if d.empty:
   results.append(dict(year=year,threshold=k,n=0,games=0,p=1.));continue
  y=(d.sog.to_numpy()>=k).astype(float);b=np.clip(poisson.sf(k-1,d.mu),.005,.995);c=np.clip(1/(1+np.exp(-(np.log(b/(1-b))-.25))),.005,.995)
  ll=lambda q:-(y*np.log(q)+(1-y)*np.log1p(-q))
  dif=ll(b)-ll(c); z=pd.DataFrame({'game':d.game,'d':dif}).groupby('game').d.agg(['sum','count']).to_numpy();n=len(z);point=float(dif.mean()); w=rng.multinomial(n,[1/n]*n,size=5000)@z; sim=w[:,0]/w[:,1]
  pv=float((1+np.count_nonzero(np.abs(sim-point)>=abs(point)))/5001)
  results.append(dict(year=year,threshold=k,n=len(d),games=n,players=int(d.player.nunique()),hits=int(y.sum()),hit_rate=float(y.mean()),baseline_mean=float(np.mean(b)),challenger_mean=float(np.mean(c)),baseline_brier=float(np.mean((b-y)**2)),challenger_brier=float(np.mean((c-y)**2)),baseline_ll=float(np.mean(ll(b))),challenger_ll=float(np.mean(ll(c))),gain=point,ci95=np.quantile(sim,[.025,.975]).tolist(),p=pv,arenas=int(d.game.map(lambda g:ident[g]['arena']).nunique()),rink_signal=signal))
# Exactly two validation-family tests, unavailable ones assigned p=1.
val=[r for r in results if r['year']==2025];ps=np.array([r.get('p',1) for r in val]);order=np.argsort(ps)
for name,mult in [('bh',1),('by',1.5)]:
 adj=np.minimum(1,np.minimum.accumulate((ps[order]*2*mult/np.arange(1,3))[::-1])[::-1])
 for i,q in zip(order,adj):val[i][name]=float(q)
out={'rows':results,'excluded':exclusions,'tests_attempted':4,'validation_family':2,'bootstrap':5000,'seed':750075,'status_note':'Exposed calibration sensitivity replay; no native asks or promotion.'}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))

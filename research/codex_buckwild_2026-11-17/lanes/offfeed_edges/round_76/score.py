"""Exposed prior-date player-shot replay fixed by the committed round 76 plan."""
from collections import defaultdict, deque, Counter
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
p=pd.concat([pd.read_csv(P.parent/'round_73/players.csv.gz',dtype={'game_id':str,'player_id':str}),pd.read_csv(P.parent/'round_74/extra_players.csv.gz',dtype={'game_id':str,'player_id':str})],ignore_index=True)
assert x.season.between(2021,2025).all() and p.season.between(2021,2025).all()
assert not p.duplicated(['game_id','player_id']).any()
def active(s):
 try:
  a,b=str(s).split(':');return int(a)*60+int(b)>0
 except (ValueError,TypeError):return False
p=p[p.role.isin(['forwards','defense']) & p.toi.map(active)].sort_values(['date','game_id','player_id'])
rows=[];exclusions={}
for year in (2024,2025):
 train=x[x.season<year].copy()
 modes=(train[train.side=='home'].groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team')[['team','venue']].rename(columns={'team':'arena','venue':'modal'}))
 a=train[train.side=='away'].merge(modes,on='arena',how='left',validate='many_to_one');a=a[a.venue==a.modal].copy()
 tt=a.groupby(['season','team'])[['sog','attempts']].transform('sum');aa=a.groupby(['season','team','arena'])[['sog','attempts']].transform('sum');den=tt.attempts-aa.attempts;num=tt.sog-aa.sog;valid=(den>0)&(a.attempts>0)
 a=a.loc[valid].copy();a['expected']=a.attempts*num[valid]/den[valid];agg=a.groupby('arena')[['sog','expected']].sum(); factors=agg[agg.expected>0].index
 ident=(x[(x.season==year)&(x.side=='away')][['gid','venue','arena']].merge(modes,on='arena',how='left',validate='many_to_one').set_index('gid').to_dict('index'))
 prev=defaultdict(lambda:[0,0,deque(maxlen=3)]); ex=Counter()
 for day,group in p.groupby('date',sort=True):
  for r in group.itertuples(index=False):
   if r.season!=year or r.home!=0:continue
   info=ident.get(r.game_id)
   if info is None:ex['unmatched_game']+=1;continue
   if info['venue']!=r.venue or info['modal']!=r.venue:ex['venue_mismatch']+=1;continue
   if info['arena'] not in factors:ex['missing_factor']+=1;continue
   n,s,last=prev[r.player_id]
   if n<3:ex['fewer_than_3_prior']+=1;continue
   rows.append((year,str(day),r.game_id,r.player_id,r.sog,(s+3.6)/(n+2),float(np.clip(np.mean(last)-s/n,-2,2))))
  for r in group.itertuples(index=False):
   v=prev[r.player_id]; v[0]+=1;v[1]+=int(r.sog);v[2].append(int(r.sog))
 exclusions[str(year)]=dict(ex)
df=pd.DataFrame(rows,columns=['year','date','game','player','sog','mu','d'])
result=[];rngg=np.random.default_rng(760076);rngd=np.random.default_rng(760077)
def prob(mu,k):
 p=np.clip(poisson.sf(k-1,mu),.005,.995);return np.clip(1/(1+np.exp(-(np.log(p/(1-p))-.25))),.005,.995)
def boot(delta,cluster,rng):
 a=pd.DataFrame({'c':cluster,'d':delta}).groupby('c').d.agg(['sum','count']).to_numpy();n=len(a)
 v=rng.multinomial(n,[1/n]*n,size=5000)@a;return v[:,0]/v[:,1]
for year in (2024,2025):
 a=df[df.year==year]
 for k in (2,3):
  y=(a.sog.to_numpy()>=k).astype(float); b=prob(a.mu.to_numpy(),k)
  def ll(q):return -(y*np.log(q)+(1-y)*np.log1p(-q))
  for name,sgn in [('persistence',1),('reversal',-1)]:
   c=prob(a.mu.to_numpy()*np.exp(sgn*.10*a.d.to_numpy()),k);delta=ll(b)-ll(c);point=float(delta.mean());gs=boot(delta,a.game,rngg);ds=boot(delta,a.date,rngd)
   result.append(dict(year=year,threshold=k,direction=name,n=len(a),games=int(a.game.nunique()),dates=int(a.date.nunique()),hit_rate=float(y.mean()),baseline_mean=float(b.mean()),challenger_mean=float(c.mean()),baseline_ll=float(ll(b).mean()),challenger_ll=float(ll(c).mean()),baseline_brier=float(np.mean((b-y)**2)),challenger_brier=float(np.mean((c-y)**2)),gain=point,game_ci95=np.quantile(gs,[.025,.975]).tolist(),date_ci95=np.quantile(ds,[.025,.975]).tolist(),p=float((1+np.count_nonzero(np.abs(gs-point)>=abs(point)))/5001)))
val=[r for r in result if r['year']==2025];ps=np.array([r['p'] for r in val]);order=np.argsort(ps)
for label,mult in [('bh',1),('by',sum(1/i for i in range(1,5)))]:
 adj=np.minimum(1,np.minimum.accumulate((ps[order]*4*mult/np.arange(1,5))[::-1])[::-1])
 for i,q in zip(order,adj):val[i][label]=float(q)
out={'rows':result,'excluded':exclusions,'comparisons':8,'validation_family':4,'bootstrap':5000,'data_note':'Exposed historical replay; recent sampled appearances, conditional on playing; no prices.'}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))

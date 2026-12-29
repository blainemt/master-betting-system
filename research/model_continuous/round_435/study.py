#!/usr/bin/env python3
import collections, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'research/model_continuous'))
import look_ledger
samples=['cbb_homewin_book_20250301_15','cbb_homewin_book_20250316_31']
assert all(look_ledger.look_count(s)==0 for s in samples)
paths={k:ROOT/'data/cbb'/f'{k}.parquet' for k in ('games','closing_lines','player_box_2025')}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''): h.update(b)
 return h.hexdigest()
hashes={k:sha(p) for k,p in paths.items()}
g=pd.read_parquet(paths['games']);g=g[g.season.eq(2025)].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['season','date','start_utc','game_id']);assert not g.game_id.duplicated().any()
p=pd.read_parquet(paths['player_box_2025'],columns=['game_id','team_id','athlete_id','minutes','starter','assists','steals']);players={}
for (gid,team),part in p.groupby(['game_id','team_id'],sort=False):
 if part.athlete_id.isna().any() or part.athlete_id.duplicated().any() or part.starter.isna().any():continue
 m=part.minutes.fillna(0)
 if (~np.isfinite(m)).any() or (m<0).any():continue
 pos=m>0;s=part.starter.astype(bool)
 if pos.sum()<5 or (s&pos).sum()!=5 or (s&~pos).any() or not 190<=m.sum()<=300:continue
 bench=pos&~s
 if m[bench].sum()<=0:continue
 if any((~np.isfinite(part.loc[pos,c])).any() or (part.loc[pos,c]<0).any() for c in ('assists','steals')):continue
 players[(int(gid),int(team))]=(float(40*part.loc[bench,'assists'].sum()/m[bench].sum()),float(200*part.loc[pos,'steals'].sum()/m.sum()))
l=pd.read_parquet(paths['closing_lines']);l=l[l.season.eq(2025)&l.phase.eq('explicit_close')].copy()
for c in ('home_ml','away_ml'):l=l[np.isfinite(l[c])&l[c].abs().ge(100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def implied(x):return np.where(x>0,100/(x+100),-x/(-x+100))
h=implied(l.home_ml.to_numpy());a=implied(l.away_ml.to_numpy());l['market']=h/(h+a);markets=l.set_index('game_id').market.to_dict()
history=collections.defaultdict(list);rows=[];exclusions=collections.Counter()
for (_,date),day in g.groupby(['season','date'],sort=True):
 for r in day.itertuples(index=False):
  selected=('2024-11-01'<=date<='2024-12-31') or ('2025-03-01'<=date<='2025-03-31')
  if not selected or not r.final or pd.isna(r.home_score) or pd.isna(r.away_score) or r.home_score==r.away_score:continue
  if r.game_id not in markets:exclusions['missing_close']+=1;continue
  previous=[history[int(t)][-1:] for t in (r.home_id,r.away_id)]
  if any(not v for v in previous):exclusions['missing_prior']+=1;continue
  vals=[];invalid=False
  for t,v in zip((r.home_id,r.away_id),previous):
   e=v[0];key=(e['id'],int(t))
   if not e['valid'] or key not in players or e['start']>=r.start_utc:invalid=True;break
   vals.append((*players[key],e['id']))
  if invalid:exclusions['invalid_prior_or_box']+=1;continue
  H,A=vals
  rows.append(dict(game_id=int(r.game_id),date=date,home_id=int(r.home_id),away_id=int(r.away_id),home_prev=H[2],away_prev=A[2],home_b=H[0],away_b=A[0],home_s=H[1],away_s=A[1],x1=H[0]-A[0],x2=A[1]-H[1],x3=H[0]*A[1]-A[0]*H[1],market=float(markets[r.game_id]),y=int(r.home_score>r.away_score)))
 for r in day.itertuples(index=False):
  valid=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score and pd.notna(r.start_utc))
  for team,sgn in ((r.home_id,1),(r.away_id,-1)):
   history[int(team)].append(dict(id=int(r.game_id),valid=valid,start=r.start_utc,margin=sgn*(r.home_score-r.away_score) if valid else None))
d=pd.DataFrame(rows);train=d[d.date.between('2024-11-01','2024-12-31')].copy();own=d[d.date.between('2025-03-01','2025-03-15')].copy();market=d[d.date.between('2025-03-16','2025-03-31')].copy()
print('support_before_fit',{'training':len(train),'standalone':len(own),'market':len(market),'exclusions':dict(exclusions)},flush=True)
assert len(train)>10 and len(own)>0 and len(market)>0 and train.y.nunique()==2 and set(own.game_id).isdisjoint(set(market.game_id))
def matrix(d,k):
 one=np.ones(len(d));x=d[['x1','x2','x3']].to_numpy()
 if k=='intercept':return one[:,None]
 if k=='feature':return np.column_stack([one,x])
 return np.column_stack([one,logit(d.market),x])
def fit(k):
 x=matrix(train,k);y=train.y.to_numpy();obj=lambda b:np.logaddexp(0,x@b).sum()-y@(x@b);grad=lambda b:x.T@(expit(x@b)-y)
 f=minimize(obj,np.zeros(x.shape[1]),jac=grad,method='BFGS',options={'gtol':1e-8,'maxiter':2000});assert np.isfinite(f.x).all() and np.max(np.abs(grad(f.x)))<1e-4,(k,f.message)
 return f.x
coef={k:fit(k) for k in ('intercept','feature','market_plus')}
for k in ('intercept','feature'):own[k]=expit(matrix(own,k)@coef[k])
market['market_plus']=expit(matrix(market,'market_plus')@coef['market_plus']);rng=np.random.default_rng(435)
def score(frame,a,b):
 y=frame.y.to_numpy();p=frame[a].to_numpy();q=frame[b].to_numpy(); groups=[np.flatnonzero(frame.date.to_numpy()==d) for d in sorted(frame.date.unique())];out={}
 for metric in ('brier','logloss'):
  def loss(v):
   if metric=='brier':return (v-y)**2
   t=np.clip(v,.001,.999);return -(y*np.log(t)+(1-y)*np.log1p(-t))
  delta=loss(p)-loss(q);draws=[]
  for _ in range(2000):
   ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draws.append(delta[ix].mean())
  out[metric]={'delta':float(delta.mean()),'ci95':list(map(float,np.quantile(draws,[.025,.975])))}
 return out
def support(f):return {'n':len(f),'dates':int(f.date.nunique()),'interaction_nonzero':int(f.x3.ne(0).sum())}
out={'hashes':hashes,'exclusions':dict(exclusions),'train':support(train),'own':support(own),'market':support(market),'coefficients':{k:list(map(float,v)) for k,v in coef.items()},'own_scores':score(own,'feature','intercept'),'market_scores':score(market,'market_plus','market'),'bootstrap_draws':2000,'seed':435}
assert hashes=={k:sha(p) for k,p in paths.items()},'inputs changed during run'
for name,frame in [('training_rows',train),('standalone_rows',own),('market_rows',market)]:frame.to_csv(OUT/(name+'.csv'),index=False,float_format='%.17g')
(OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for sample,key,frame in zip(samples,['own_scores','market_scores'],[own,market]):
 for metric,item in out[key].items():look_ledger.register_look(sample,435,metric,item['delta'],item['ci95'],len(frame))
print(json.dumps(out,indent=2))

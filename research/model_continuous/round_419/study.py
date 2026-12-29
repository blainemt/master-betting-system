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
samples=['cbb_homewin_book_20261112_14_streak_close_419','cbb_homewin_book_20261115_17_streak_close_419']
assert all(look_ledger.look_count(s)==0 for s in samples)
paths={k:ROOT/'data/cbb'/f'{k}.parquet' for k in ('games','closing_lines')}
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
hashes={k:sha(p) for k,p in paths.items()}
g=pd.read_parquet(paths['games']); g=g[g.season.isin([2026,2027])].copy(); g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); g=g.sort_values(['date','start_utc','game_id']); assert not g.game_id.duplicated().any()
l=pd.read_parquet(paths['closing_lines']); l=l[(l.season.isin([2026,2027]))&(l.phase=='explicit_close')].copy()
for c in ['home_ml','away_ml']: l=l[np.isfinite(l[c])&(l[c].abs()>=100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def implied(x):return np.where(x>0,100/(x+100),-x/(-x+100))
h=implied(l.home_ml.to_numpy()); a=implied(l.away_ml.to_numpy()); l['market']=h/(h+a); market=l.set_index('game_id').market.to_dict()
history=collections.defaultdict(list); rows=[]; exclusions=collections.Counter()
for (season,date),day in g.groupby(['season','date'],sort=True):
 for r in day.itertuples(index=False):
  selected=(season==2026 and '2025-11-01'<=date<='2026-02-28') or (season==2027 and '2026-11-12'<=date<='2026-11-17')
  if not selected or not r.final or pd.isna(r.home_score) or pd.isna(r.away_score) or r.home_score==r.away_score: continue
  hs=[history[(season,int(t))][-3:] for t in (r.home_id,r.away_id)]
  if r.game_id not in market: exclusions['missing_close']+=1; continue
  if any(len(x)<3 or any(not t['valid'] for t in x) for x in hs): exclusions['invalid_prior_three']+=1; continue
  def streak(xs):
   s=0
   for x in reversed(xs):
    if not x['win']: break
    s+=1
   return s
  st=[streak(x) for x in hs]; cf=[sum(t['close'] for t in x)/3 for x in hs]
  rows.append(dict(game_id=int(r.game_id),date=date,season=int(season),x1=(st[0]-st[1])/3,x2=cf[1]-cf[0],x3=(st[0]*cf[1]-st[1]*cf[0])/3,market=float(market[r.game_id]),y=int(r.home_score>r.away_score)))
 # A same-day game is deliberately not made available until the next day.
 for r in day.itertuples(index=False):
  valid=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score)
  for team,score,opp in [(r.home_id,r.home_score,r.away_score),(r.away_id,r.away_score,r.home_score)]:
   history[(season,int(team))].append(dict(valid=valid,win=bool(score>opp) if valid else False,close=bool(abs(score-opp)<=5) if valid else False))
d=pd.DataFrame(rows); train=d[(d.season==2026)].copy(); own=d[d.date.between('2026-11-12','2026-11-14')].copy(); mkt=d[d.date.between('2026-11-15','2026-11-17')].copy()
assert len(train)>10 and len(own)>0 and len(mkt)>0 and train.y.nunique()==2
assert set(own.game_id).isdisjoint(set(mkt.game_id))
def matrix(d,kind):
 ones=np.ones(len(d)); feat=d[['x1','x2','x3']].to_numpy()
 if kind=='intercept': return ones[:,None]
 if kind=='feature': return np.column_stack([ones,feat])
 return np.column_stack([ones,logit(d.market),feat])
def fit(kind):
 x=matrix(train,kind); y=train.y.to_numpy(); f=lambda b: np.logaddexp(0,x@b).sum()-y@(x@b); jac=lambda b:x.T@(expit(x@b)-y)
 r=minimize(f,np.zeros(x.shape[1]),jac=jac,method='BFGS',options={'gtol':1e-8,'maxiter':2000}); assert np.isfinite(r.x).all() and np.max(np.abs(jac(r.x)))<1e-4
 return r.x
coef={k:fit(k) for k in ('intercept','feature','market_plus')}
for k in ('intercept','feature'): own[k]=expit(matrix(own,k)@coef[k])
mkt['market_plus']=expit(matrix(mkt,'market_plus')@coef['market_plus'])
rng=np.random.default_rng(419)
def score(frame,a,b):
 y=frame.y.to_numpy(); p=frame[a].to_numpy(); q=frame[b].to_numpy()
 def losses(p):
  t=np.clip(p,.001,.999); return {'brier':(p-y)**2,'logloss':-(y*np.log(t)+(1-y)*np.log1p(-t))}
 A=losses(p); B=losses(q); ids=[np.flatnonzero(frame.date.to_numpy()==day) for day in sorted(frame.date.unique())]; result={}
 for metric in ('brier','logloss'):
  x=A[metric]-B[metric]; draws=[]
  for _ in range(2000):
   ix=np.concatenate([ids[i] for i in rng.integers(0,len(ids),len(ids))]); draws.append(x[ix].mean())
  result[metric]={'delta':float(x.mean()),'ci95':list(map(float,np.quantile(draws,[.025,.975])))}
 return result
out={'hashes':hashes,'exclusions':dict(exclusions),'train_n':len(train),'train_dates':train.date.nunique(),'coefficients':{k:list(map(float,v)) for k,v in coef.items()},'own_n':len(own),'own_dates':own.date.nunique(),'own_scores':score(own,'feature','intercept'),'market_n':len(mkt),'market_dates':mkt.date.nunique(),'market_scores':score(mkt,'market_plus','market'),'bootstrap_draws':2000,'seed':419}
assert hashes=={k:sha(p) for k,p in paths.items()},'input changed during run'
own.to_csv(OUT/'standalone_rows.csv',index=False,float_format='%.17g'); mkt.to_csv(OUT/'market_rows.csv',index=False,float_format='%.17g'); (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for sample,key,n in zip(samples,['own_scores','market_scores'],[len(own),len(mkt)]):
 for metric,item in out[key].items(): look_ledger.register_look(sample,419,metric,item['delta'],item['ci95'],n)
print(json.dumps(out,indent=2))

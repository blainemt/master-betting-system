#!/usr/bin/env python3
"""Preregistered exposed CBB rotation diagnostic, no exchange calls."""
import collections, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'research/model_continuous'))
import look_ledger
samples=['cbb_book_homewin_20261118_20_rotation_418','cbb_book_homewin_20261121_24_rotation_418']
assert not any(look_ledger.is_closed(s) or look_ledger.look_count(s) for s in samples)
files={s:ROOT/'data/cbb'/f'{s}.parquet' for s in ('games','participation','player_box_2027','closing_lines')}
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
hashes={k:sha(v) for k,v in files.items()}
g=pd.read_parquet(files['games']); g=g[g.season.eq(2027)].copy(); g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); g=g.sort_values(['start_utc','game_id'])
assert not g.game_id.duplicated().any()
p=pd.read_parquet(files['participation']); p=p[p.season.eq(2027)&p.athlete_id.notna()&p.minutes.notna()&p.minutes.ge(0)].copy(); p['athlete_id']=p.athlete_id.astype(int)
b=pd.read_parquet(files['player_box_2027']); b=b[b.season.eq(2027)&b.athlete_id.notna()&b.minutes.notna()&b.minutes.ge(0)&b.starter.notna()].copy()
parts={k:v for k,v in p.groupby(['game_id','team_id'],sort=False)}; boxes={k:v for k,v in b.groupby(['game_id','team_id'],sort=False)}
shares={}
for key,a in parts.items():
 q=boxes.get(key)
 if q is None or len(a)<5 or len(a)!=a.athlete_id.nunique() or len(q)!=q.athlete_id.nunique(): continue
 aa=a.set_index('athlete_id').minutes; qq=q.set_index('athlete_id')
 if set(aa.index)!=set(qq.index) or not np.allclose(aa.sort_index().to_numpy(),qq.minutes.sort_index().to_numpy(),atol=.01): continue
 total=float(q.minutes.sum())
 if total<=0: continue
 shares[tuple(map(int,key))]=float(q.loc[~q.starter.astype(bool),'minutes'].sum()/total)
l=pd.read_parquet(files['closing_lines']); l=l[(l.season==2027)&(l.phase=='explicit_close')].copy()
for c in ['home_ml','away_ml']: l=l[np.isfinite(l[c]) & (l[c].abs()>=100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def implied(x):
 return np.where(x>0,100/(x+100),-x/(-x+100))
h=implied(l.home_ml.to_numpy()); a=implied(l.away_ml.to_numpy()); l['market']=h/(h+a); market=l.set_index('game_id').market.to_dict()
prior={}; rows=[]; exc=collections.Counter()
for r in g.itertuples(index=False):
 if '2026-11-01'<=r.date<='2026-11-24' and r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score:
  pr=[prior.get(int(t)) for t in (r.home_id,r.away_id)]
  if r.game_id not in market: exc['invalid_or_missing_close']+=1
  elif any(x is None for x in pr): exc['no_prior_game']+=1
  elif any(not x['final'] or x['date']>=r.date or x['share'] is None or x['total'] is None for x in pr): exc['invalid_prior_game_or_participation']+=1
  else: rows.append(dict(game_id=int(r.game_id),date=r.date,feature=(pr[0]['share']*pr[0]['total']-pr[1]['share']*pr[1]['total'])/200,market=float(market[r.game_id]),y=int(r.home_score>r.away_score)))
 for t in (r.home_id,r.away_id):
  prior[int(t)]=dict(final=bool(r.final),date=r.date,share=shares.get((int(r.game_id),int(t))),total=float(r.home_score+r.away_score) if pd.notna(r.home_score) and pd.notna(r.away_score) else None)
d=pd.DataFrame(rows); train=d[d.date.le('2026-11-17')].copy(); own=d[d.date.between('2026-11-18','2026-11-20')].copy(); mkt=d[d.date.between('2026-11-21','2026-11-24')].copy()
assert len(train)>10 and len(own)>0 and len(mkt)>0 and train.y.nunique()==2 and train.feature.nunique()>1
assert set(own.game_id).isdisjoint(mkt.game_id)
def matrix(d,kind):
 if kind=='intercept': return np.ones((len(d),1))
 if kind=='standalone': return np.column_stack([np.ones(len(d)),d.feature])
 return np.column_stack([np.ones(len(d)),logit(d.market),d.feature])
def fit(kind):
 x=matrix(train,kind); y=train.y.to_numpy()
 f=lambda b:np.logaddexp(0,x@b).sum()-y@(x@b)
 jac=lambda b:x.T@(expit(x@b)-y)
 r=minimize(f,np.zeros(x.shape[1]),jac=jac,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 assert np.isfinite(r.x).all() and np.max(np.abs(jac(r.x)))<1e-4
 return r.x
coef={k:fit(k) for k in ('intercept','standalone','market_plus')}
for k in ('intercept','standalone'): own[k]=expit(matrix(own,k)@coef[k])
mkt['market_plus']=expit(matrix(mkt,'market_plus')@coef['market_plus'])
def losses(p,y):
 p=np.asarray(p); y=np.asarray(y); q=np.clip(p,.001,.999)
 return {'brier':(p-y)**2,'logloss':-(y*np.log(q)+(1-y)*np.log1p(-q))}
rng=np.random.default_rng(418)
def score(frame,a,b):
 A=losses(frame[a],frame.y); B=losses(frame[b],frame.y); ids=[np.flatnonzero(frame.date.to_numpy()==day) for day in sorted(frame.date.unique())]; result={}
 for metric in ('brier','logloss'):
  x=A[metric]-B[metric]; draws=[]
  for _ in range(2000):
   idx=np.concatenate([ids[i] for i in rng.integers(0,len(ids),len(ids))]); draws.append(x[idx].mean())
  result[metric]={'delta':float(x.mean()),'ci95':list(map(float,np.quantile(draws,[.025,.975])))}
 return result
results={'hashes':hashes,'exclusions':dict(exc),'train_n':len(train),'train_dates':train.date.nunique(),'train_feature_range':[float(train.feature.min()),float(train.feature.max())],'coefficients':{k:list(map(float,v)) for k,v in coef.items()},'own_n':len(own),'own_dates':own.date.nunique(),'own_feature_range':[float(own.feature.min()),float(own.feature.max())],'own_scores':score(own,'standalone','intercept'),'market_n':len(mkt),'market_dates':mkt.date.nunique(),'market_feature_range':[float(mkt.feature.min()),float(mkt.feature.max())],'market_scores':score(mkt,'market_plus','market'),'seed':418,'bootstrap_draws':2000}
assert hashes=={k:sha(v) for k,v in files.items()},'input changed during run'
own.to_csv(OUT/'standalone_rows.csv',index=False,float_format='%.17g'); mkt.to_csv(OUT/'market_rows.csv',index=False,float_format='%.17g')
(OUT/'results.json').write_text(json.dumps(results,indent=2)+'\n')
for sample,key in zip(samples,['own_scores','market_scores']):
 for metric,item in results[key].items(): look_ledger.register_look(sample,418,metric,item['delta'],item['ci95'],results['own_n' if key=='own_scores' else 'market_n'])
print(json.dumps(results,indent=2))

#!/usr/bin/env python3
"""Frozen retrospective CBB fatigue diagnostic; no exchange interactions."""
import hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
files={k:ROOT/'data/cbb'/f'{k}.parquet' for k in ['games','closing_lines','participation']}
g=pd.read_parquet(files['games']); g=g[g.season.eq(2027)].copy()
g['pt_date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
g=g.sort_values(['start_utc','game_id'])
p=pd.read_parquet(files['participation']); p=p[p.season.eq(2027)].copy()
p=p[p.athlete_id.notna() & p.minutes.notna() & p.minutes.ge(0)].copy()
# Fail closed on duplicate player entries instead of double-counting.
counts=p.groupby(['game_id','team_id']).agg(n=('athlete_id','nunique'), rows=('athlete_id','size'), total=('minutes','sum'))
p['heavy']=p.minutes.where(p.minutes.ge(30),0)
heavy=p.groupby(['game_id','team_id']).heavy.sum()
valid=counts[(counts.n>=5)&(counts.n==counts.rows)&(counts.total>0)].join(heavy)
loads={(int(a),int(b)):float(v)/200 for (a,b),v in valid.heavy.items()}
l=pd.read_parquet(files['closing_lines']); l=l[(l.season==2027)&(l.phase=='explicit_close')].copy()
for c in ['home_ml','away_ml']:
 l=l[np.isfinite(l[c]) & (l[c].abs()>=100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def implied(x):
 out=np.empty_like(x,dtype=float); pos=x>0
 out[pos]=100/(x[pos]+100); out[~pos]=-x[~pos]/(-x[~pos]+100)
 return out
h=implied(l.home_ml.to_numpy()); a=implied(l.away_ml.to_numpy()); l['market']=h/(h+a)
market=l.set_index('game_id').market.to_dict()
previous={}; rows=[]; excludes={}
def exclude(x): excludes[x]=excludes.get(x,0)+1
for r in g.itertuples(index=False):
 day=r.pt_date
 if '2026-11-01'<=day<='2026-12-01' and r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score:
  prior=[previous.get(int(t)) for t in (r.home_id,r.away_id)]
  if r.game_id not in market: exclude('missing_valid_moneyline')
  elif any(v is None for v in prior): exclude('missing_previous_game')
  elif any(not v['final'] or v['date']>=day or (v['id'],v['team']) not in loads for v in prior): exclude('invalid_previous_game_or_participation')
  else:
   x=[]
   for v in prior:
    hours=(r.start_utc-v['start']).total_seconds()/3600
    x.append(loads[(v['id'],v['team'])] * (0 < hours <= 48))
   rows.append({'game_id':int(r.game_id),'date':day,'feature':x[0]-x[1], 'market':market[r.game_id], 'y':int(r.home_score>r.away_score)})
 # Retain latest scheduled game, not latest eligible box, to prevent skipping missing prior games.
 for t in (r.home_id,r.away_id):
  previous[int(t)]={'id':int(r.game_id),'team':int(t),'final':bool(r.final),'date':day,'start':r.start_utc}
d=pd.DataFrame(rows); train=d[d.date.le('2026-11-24')].copy(); test=d[d.date.ge('2026-11-25')].copy()
def fit(x,y):
 def f(b):
  z=x@b
  return np.logaddexp(0,z).sum()-y@z
 def jac(b): return x.T@(expit(x@b)-y)
 res=minimize(f,np.zeros(x.shape[1]),jac=jac,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 if not np.isfinite(res.x).all() or np.max(np.abs(jac(res.x)))>1e-4: raise RuntimeError(f'fit failed: {res.message}')
 return res.x
def matrix(df,kind):
 if kind=='intercept': return np.ones((len(df),1))
 if kind=='standalone': return np.column_stack([np.ones(len(df)),df.feature])
 return np.column_stack([np.ones(len(df)),logit(df.market),df.feature])
if len(train)==0 or len(test)==0 or train.y.nunique()!=2 or train.feature.nunique()<2: raise RuntimeError('Insufficient training/test support')
coefs={k:fit(matrix(train,k),train.y.to_numpy()) for k in ('intercept','standalone','market_plus')}
for k in coefs: test[k]=expit(matrix(test,k)@coefs[k])
# Descriptive date-cluster sandwich, with conventional finite-cluster correction.
def coefficient_interval(kind):
 x=matrix(train,kind); yy=train.y.to_numpy(); prob=expit(x@coefs[kind])
 bread=np.linalg.inv(x.T@((prob*(1-prob))[:,None]*x)); meat=np.zeros_like(bread)
 days=train.date.to_numpy(); unique=np.unique(days)
 for day in unique:
  mask=days==day; score=x[mask].T@(yy[mask]-prob[mask]); meat+=np.outer(score,score)
 correction=len(unique)/(len(unique)-1)*(len(yy)-1)/(len(yy)-x.shape[1])
 se=np.sqrt(np.diag(bread@meat@bread)*correction)
 return {'coefficient':float(coefs[kind][-1]), 'ci95':list(map(float,[coefs[kind][-1]-1.96*se[-1],coefs[kind][-1]+1.96*se[-1]]))}
def losses(p,y):
 p=np.clip(np.asarray(p),0.001,0.999); y=np.asarray(y)
 return {'brier':(p-y)**2,'logloss':-(y*np.log(p)+(1-y)*np.log1p(-p))}
y=test.y.to_numpy(); ls={k:losses(test[k],y) for k in ['market','intercept','standalone','market_plus']}
rng=np.random.default_rng(416); dates=np.array(sorted(test.date.unique())); ids=[np.flatnonzero(test.date.to_numpy()==x) for x in dates]
def comparison(a,b):
 result={}
 for metric in ['brier','logloss']:
  delta=ls[a][metric]-ls[b][metric]; boots=[]
  for _ in range(2000):
   idx=np.concatenate([ids[i] for i in rng.integers(0,len(ids),size=len(ids))]); boots.append(delta[idx].mean())
  result[metric]={'delta':float(delta.mean()),'ci95':list(map(float,np.quantile(boots,[.025,.975])))}
 return result
result={'input_sha256':{k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items()},'train_n':len(train),'test_n':len(test),'train_dates':int(train.date.nunique()),'test_dates':int(test.date.nunique()),'train_feature_nonzero':int(train.feature.ne(0).sum()),'test_feature_nonzero':int(test.feature.ne(0).sum()),'train_feature_range':[float(train.feature.min()),float(train.feature.max())],'test_feature_range':[float(test.feature.min()),float(test.feature.max())],'coefficients':{k:list(map(float,v)) for k,v in coefs.items()},'training_feature_ci':{k:coefficient_interval(k) for k in ['standalone','market_plus']},'losses':{k:{m:float(v.mean()) for m,v in val.items()} for k,val in ls.items()},'standalone_minus_intercept':comparison('standalone','intercept'),'market_plus_minus_market':comparison('market_plus','market'),'exclusions':excludes,'bootstrap_draws':2000,'seed':416}
test.to_csv(OUT/'test_rows.csv',index=False,float_format='%.12g')
(OUT/'fatigue_results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))

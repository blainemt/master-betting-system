#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
from scipy.optimize import minimize
R=Path(__file__).resolve().parents[3]; O=Path(__file__).resolve().parent
res=json.loads((O/'results.json').read_text())
for k in ('games','closing_lines'):
 p=R/'data/cbb'/f'{k}.parquet'; assert hashlib.sha256(p.read_bytes()).hexdigest()==res['hashes'][k]
g=pd.read_parquet(R/'data/cbb/games.parquet'); g=g[g.season.isin([2026,2027])].copy(); g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); g=g.sort_values(['date','start_utc','game_id'])
l=pd.read_parquet(R/'data/cbb/closing_lines.parquet'); l=l[l.phase.eq('explicit_close') & l.home_ml.abs().ge(100) & l.away_ml.abs().ge(100)].sort_values(['game_id','priority','provider_id','book']).drop_duplicates('game_id').set_index('game_id')
team={}
for r in g.itertuples():
 valid=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score)
 for t,own,opp in ((r.home_id,r.home_score,r.away_score),(r.away_id,r.away_score,r.home_score)):
  team.setdefault((r.season,t),[]).append((r.date,valid, bool(own>opp) if valid else False, bool(abs(own-opp)<=5) if valid else False))
def feat(r):
 sub=[]
 for t in (r.home_id,r.away_id):
  arr=team[(r.season,t)]; dates=np.array([x[0] for x in arr]); ix=np.searchsorted(dates,r.date,side='left'); prev=arr[max(0,ix-3):ix]
  if len(prev)!=3 or not all(x[1] for x in prev): return None
  streak=0
  for x in prev[::-1]:
   if not x[2]: break
   streak+=1
  sub.append((streak,sum(x[3] for x in prev)/3))
 (sh,ch),(sa,ca)=sub
 return [(sh-sa)/3,ca-ch,(sh*ca-sa*ch)/3]
def ip(x):return 100/(x+100) if x>0 else -x/(-x+100)
def rebuild(r):
 if not (r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score and r.game_id in l.index):return None
 x=feat(r)
 if x is None:return None
 line=l.loc[r.game_id]; h=ip(line.home_ml); a=ip(line.away_ml)
 return x+[h/(h+a),int(r.home_score>r.away_score)]
train=[]
for r in g[(g.season==2026)&g.date.between('2025-11-01','2026-02-28')].itertuples():
 x=rebuild(r)
 if x is not None:train.append(x)
train=np.array(train); assert len(train)==res['train_n']; y=train[:,-1]
matrices={'intercept':np.ones((len(y),1)),'feature':np.column_stack([np.ones(len(y)),train[:,:3]]),'market_plus':np.column_stack([np.ones(len(y)),logit(train[:,3]),train[:,:3]])}
max_coef=0
for name,X in matrices.items():
 f=lambda b:np.logaddexp(0,X@b).sum()-y@(X@b)
 fit=minimize(f,np.array(res['coefficients'][name]),method='BFGS',options={'gtol':1e-8})
 max_coef=max(max_coef,float(np.max(np.abs(fit.x-res['coefficients'][name]))))
 assert np.linalg.norm(X.T@(expit(X@np.array(res['coefficients'][name]))-y),ord=np.inf)<1e-4
rng=np.random.default_rng(419); output={}; verified=0
for fname,metric_key,model,base in [('standalone_rows.csv','own_scores','feature','intercept'),('market_rows.csv','market_scores','market_plus','market')]:
 frame=pd.read_csv(O/fname); assert frame.game_id.is_unique; check=g.set_index('game_id')
 for z in frame.itertuples():
  raw=check.loc[z.game_id]; r=next(g[g.game_id.eq(z.game_id)].itertuples()); val=rebuild(r); assert val is not None
  assert np.allclose(val, [z.x1,z.x2,z.x3,z.market,z.y],atol=1e-12)
  for label in [model]+([base] if base!='market' else []):
   x=np.array(([1] if label=='intercept' else [1,z.x1,z.x2,z.x3] if label=='feature' else [1,logit(z.market),z.x1,z.x2,z.x3])); assert abs(expit(x@np.array(res['coefficients'][label]))-getattr(z,label))<1e-12
  verified+=1
 y=frame.y.to_numpy(); p=frame[model].to_numpy(); q=frame[base].to_numpy(); groups=[np.flatnonzero(frame.date.to_numpy()==d) for d in sorted(frame.date.unique())]
 for metric in ('brier','logloss'):
  def loss(v):
   if metric=='brier':return (v-y)**2
   v=np.clip(v,.001,.999);return -(y*np.log(v)+(1-y)*np.log1p(-v))
  x=loss(p)-loss(q); means=[]
  for _ in range(2000):
   ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);means.append(x[ix].mean())
  delta=x.mean(); ci=np.quantile(means,[.025,.975]); ref=res[metric_key][metric]
  assert np.isclose(delta,ref['delta'],atol=1e-12) and np.allclose(ci,ref['ci95'],atol=1e-12)
  output[metric_key+'_'+metric]={'delta':float(delta),'ci95':ci.tolist()}
output.update(train_n=len(train),rows_verified=verified,max_coefficient_refit_difference=max_coef,source_hashes_verified=True)
(O/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output,indent=2))

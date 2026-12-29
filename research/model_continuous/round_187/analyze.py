#!/usr/bin/env python3
import collections, hashlib, io, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

D=Path(__file__).resolve().parent
ROOT=D.parents[2]
paths={'source':D.parent/'round_185/cohort.json','games':ROOT/'data/cbb/games.parquet'}
blobs={k:p.read_bytes() for k,p in paths.items()}
hashes={k:hashlib.sha256(v).hexdigest() for k,v in blobs.items()}
src=json.loads(blobs['source']);g=pd.read_parquet(io.BytesIO(blobs['games']),columns=['game_id','season','start_utc','final','home_id','away_id','home_conference','away_conference'])
ids={r['game_id'] for rows in src.values() for r in rows}
snapshot=g[(g.season.isin([2025,2026])) | g.game_id.astype(str).isin(ids)].copy()
snapshot.to_csv(D/'games_snapshot.csv',index=False)
hashes['games_snapshot']=hashlib.sha256((D/'games_snapshot.csv').read_bytes()).hexdigest()
g.game_id=g.game_id.astype(str);g.start_utc=pd.to_datetime(g.start_utc,utc=True,errors='coerce')
dup=set(g.loc[g.game_id.duplicated(False),'game_id']); g=g[~g.game_id.isin(dup)]
target={r.game_id:r for r in g.itertuples()};hist=collections.defaultdict(list)
for r in g.itertuples():
 if r.season not in (2025,2026) or r.final != True or pd.isna(r.start_utc) or pd.isna(r.home_id) or pd.isna(r.away_id):continue
 ids=tuple(sorted((str(r.home_id),str(r.away_id))))
 if ids[0]==ids[1]:continue
 hist[ids].append((r.start_utc.strftime('%Y-%m-%d'),r.game_id,int(r.season)))
for a in hist.values():a.sort()
out={};exclude={}
for group,rows in src.items():
 out[group]=[];cnt=collections.Counter()
 for row in rows:
  gid=row['game_id'];match=target.get(gid);a=row.get('home_id');b=row.get('away_id')
  if not a or not b or a==b or match is None or pd.isna(match.start_utc) or str(match.home_id)!=a or str(match.away_id)!=b or match.start_utc.strftime('%Y-%m-%d')!=row['date']:
   cnt['invalid_target_identity']+=1;continue
  earlier=[list(t) for t in hist[tuple(sorted((a,b)))] if t[0]<row['date']]
  new=dict(row);new['meetings']=earlier;new['h']=int(bool(earlier));out[group].append(new)
 exclude[group]=dict(cnt)
def design(rows,interact):
 x=np.array([r['attendance']/10000 for r in rows]);z=np.array([r['visitor_attendance']/10000 for r in rows]);s=np.array([r['host_crowd_sd']/10000 for r in rows]);h=np.array([r['h'] for r in rows]);return np.column_stack([np.ones(len(rows)),x,z,s,h]+([s*h] if interact else []))
def fit(rows,interact):
 A=design(rows,interact);y=np.array([r['y'] for r in rows]);off=logit([r['mid'] for r in rows])
 def f(b):
  t=off+A@b;return float(np.logaddexp(0,t).sum()-y@t+.5*b@b)
 def grad(b):return A.T@(expit(off+A@b)-y)+b
 opt=minimize(f,np.zeros(A.shape[1]),jac=grad,method='BFGS',tol=1e-10);norm=float(np.linalg.norm(grad(opt.x)))
 if norm>=1e-6:raise RuntimeError(f'gradient {norm}')
 return opt.x,norm
def losses(p,y):
 q=np.clip(p,.001,.999);return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
res={'source_sha256':hashes,'excluded':exclude}
for group,rows in out.items():
 res[group]={'n':len(rows),'games':len({r['game_id'] for r in rows}),'dates':sorted({r['date'] for r in rows}),'hits':sum(r['y'] for r in rows),'prior_meeting':sum(r['h'] for r in rows),'no_prior_meeting':sum(not r['h'] for r in rows)}
train,test=out['train'],out['test']
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train) and 0<sum(r['h'] for r in train)<len(train):
 bc,gc=fit(train,True);ba,ga=fit(train,False);res['fit']={'candidate':bc.tolist(),'comparator':ba.tolist(),'candidate_gradient_norm':gc,'comparator_gradient_norm':ga}
 off=logit([r['mid'] for r in test]);y=np.array([r['y'] for r in test]);ps={'candidate':expit(off+design(test,True)@bc),'comparator':expit(off+design(test,False)@ba),'mid':np.array([r['mid'] for r in test]),'ask':np.array([r['ask'] for r in test])};scores={}
 res['metrics']={}
 for name,p in ps.items():
  scores[name]=losses(p,y);res['metrics'][name]={'mean_p':float(p.mean()),'brier':float(scores[name][0].mean()),'logloss':float(scores[name][1].mean())}
 for row,p,q in zip(test,ps['candidate'],ps['comparator']):row['candidate']=float(p);row['comparator']=float(q)
 res['candidate_minus']={}
 for name in ('comparator','ask'):
  db=scores['candidate'][0]-scores[name][0];dl=scores['candidate'][1]-scores[name][1];v={'brier':float(db.mean()),'logloss':float(dl.mean())};dates=res['test']['dates']
  if len(dates)>=10:
   groups=[np.array([i for i,r in enumerate(test) if r['date']==d]) for d in dates];rng=np.random.default_rng(187);draws=[]
   for _ in range(10000):
    ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draws.append([db[ix].mean(),dl[ix].mean()])
   q=np.quantile(draws,[.025,.975],axis=0);v['brier_ci95']=q[:,0].tolist();v['logloss_ci95']=q[:,1].tolist()
  res['candidate_minus'][name]=v
else:res['fit']='insufficient eligible data'
(D/'cohort.json').write_text(json.dumps(out,separators=(',',':'))+'\n');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))

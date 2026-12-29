#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
R=Path(__file__).resolve().parents[3]; D=Path(__file__).resolve().parent
source=R/'research/model_continuous/round_183/cohort.json'; gp=R/'data/cbb/games.parquet'; sd=R/'data/cbb/summaries'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
ghash=sha(gp); g=pd.read_parquet(gp,columns=['game_id','season','start_utc','final','home_id','away_id']);assert sha(gp)==ghash
g.game_id=g.game_id.astype(str);g.start_utc=pd.to_datetime(g.start_utc,utc=True,errors='coerce');g=g[(g.season==2027)&g.start_utc.notna()];g=g[~g.game_id.duplicated(False)]
byid={r.game_id:r for r in g.itertuples()};hist=collections.defaultdict(list);summaryhash={}
for r in g.itertuples():
 if r.final != True:continue
 p=sd/(r.game_id+'.json')
 if not p.is_file():continue
 try:
  raw=p.read_bytes();info=json.loads(raw).get('gameInfo') or {};a=info.get('attendance')
  if not isinstance(a,(int,float)) or isinstance(a,bool) or not math.isfinite(a) or a<=0:continue
  teams=[str(r.home_id),str(r.away_id)]
  if any(t in ('None','nan','<NA>') for t in teams) or teams[0]==teams[1]:continue
  rec=(r.start_utc.isoformat(),r.game_id,float(a))
  for team in teams:hist[team].append(rec)
  summaryhash[r.game_id]=hashlib.sha256(raw).hexdigest()
 except (OSError,ValueError,TypeError):continue
for h in hist.values():h.sort(reverse=True)
s=json.loads(source.read_text());out={'train':[],'test':[]};ex=collections.Counter()
for group in out:
 for orig in s[group]:
  r=byid.get(orig['game_id'])
  if r is None or str(r.home_id)!=orig['home_id'] or str(r.start_utc)!=str(pd.Timestamp(orig['start'])):ex[group+'_unmatched']+=1;continue
  away=str(r.away_id)
  if away in ('None','nan','<NA>',orig['home_id']):ex[group+'_away_missing']+=1;continue
  prior=[h for h in hist[away] if h[0][:10]<orig['date']][:3]
  if not prior:ex[group+'_no_prior_visitor']+=1;continue
  row=dict(orig);row['away_id']=away;row['visitor_prior']=[list(x) for x in prior];row['visitor_attendance']=sum(x[2] for x in prior)/len(prior);out[group].append(row)
train,test=out['train'],out['test'];res={'source_sha256':{'round_183_cohort':sha(source),'games':ghash},'summary_sha256':{gid:summaryhash[gid] for row in train+test for _,gid,_ in row['visitor_prior']},'exclusions':dict(ex),'train_n':len(train),'test_n':len(test),'train_games':len({r['game_id'] for r in train}),'test_games':len({r['game_id'] for r in test}),'train_dates':sorted({r['date'] for r in train}),'test_dates':sorted({r['date'] for r in test}),'train_hits':sum(r['y'] for r in train),'test_hits':sum(r['y'] for r in test)}
def design(rows,interaction):
 x=np.array([r['attendance']/10000 for r in rows]);z=np.array([r['visitor_attendance']/10000 for r in rows]);return np.column_stack([np.ones(len(rows)),x,z]+([x*z] if interaction else []))
def fit(rows,interaction):
 X=design(rows,interaction);y=np.array([r['y'] for r in rows]);offset=logit([r['mid'] for r in rows])
 def f(b):
  t=offset+X@b;return float(np.logaddexp(0,t).sum()-y@t+0.5*b@b)
 def jac(b):return X.T@(expit(offset+X@b)-y)+b
 opt=minimize(f,np.zeros(X.shape[1]),jac=jac,method='BFGS',tol=1e-10)
 if np.linalg.norm(jac(opt.x))>1e-6:raise RuntimeError('optimization failed '+str(opt))
 return opt.x,np.linalg.norm(jac(opt.x))
def losses(p,y):
 q=np.clip(p,.001,.999);return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train):
 b,g1=fit(train,True);a,g0=fit(train,False);res['fit']={'interaction':b.tolist(),'additive':a.tolist(),'interaction_grad':float(g1),'additive_grad':float(g0)}
 off=logit([r['mid'] for r in test]);preds={'candidate':expit(off+design(test,True)@b),'additive':expit(off+design(test,False)@a),'mid':np.array([r['mid'] for r in test]),'ask':np.array([r['ask'] for r in test])};y=np.array([r['y'] for r in test]);res['metrics']={};res['candidate_minus']={}
 for k,p in preds.items():
  bb,ll=losses(p,y);res['metrics'][k]={'mean':float(p.mean()),'brier':float(bb.mean()),'logloss':float(ll.mean())}
 for row,p,q in zip(test,preds['candidate'],preds['additive']):row['candidate']=float(p);row['additive']=float(q)
 cb,cl=losses(preds['candidate'],y)
 for k in ['additive','mid','ask']:
  bb,ll=losses(preds[k],y);db=cb-bb;dl=cl-ll;d={'brier':float(db.mean()),'logloss':float(dl.mean())}
  if len(res['test_dates'])>=10:
   groups=[np.array([i for i,r in enumerate(test) if r['date']==day]) for day in res['test_dates']];rng=np.random.default_rng(184);v=[]
   for _ in range(10000):
    idx=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);v.append((db[idx].mean(),dl[idx].mean()))
   v=np.array(v);d['brier_ci95']=np.quantile(v[:,0],[.025,.975]).tolist();d['logloss_ci95']=np.quantile(v[:,1],[.025,.975]).tolist()
  res['candidate_minus'][k]=d
 res['test_feature_median']={'host':float(np.median([r['attendance'] for r in test])),'visitor':float(np.median([r['visitor_attendance'] for r in test]))}
else:res['fit']='insufficient data'
(D/'cohort.json').write_text(json.dumps(out,separators=(',',':'))+'\n');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='summary_sha256'},indent=2))

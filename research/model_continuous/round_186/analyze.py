#!/usr/bin/env python3
import bisect, collections, hashlib, json, math
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
D=Path(__file__).resolve().parent; ROOT=D.parents[2]
src=D.parent/'round_185/cohort.json'; gp=ROOT/'data/cbb/games.parquet'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
hashes={'cohort':sha(src),'games':sha(gp)}
g=pd.read_parquet(gp,columns=['game_id','season','start_utc','final','home_id','away_id','home_score','away_score'])
assert sha(gp)==hashes['games'];g.game_id=g.game_id.astype(str);g.start_utc=pd.to_datetime(g.start_utc,utc=True,errors='coerce');g=g[(g.season==2027)&g.start_utc.notna()];g=g[~g.game_id.duplicated(False)]
byid={r.game_id:r for r in g.itertuples()};history=collections.defaultdict(list)
for r in g.itertuples():
 if r.final != True or pd.isna(r.home_score) or pd.isna(r.away_score) or r.home_score==r.away_score or pd.isna(r.home_id) or pd.isna(r.away_id):continue
 home,away=str(r.home_id),str(r.away_id)
 if home==away:continue
 date=r.start_utc.strftime('%Y-%m-%d');history[home].append((date,r.game_id,int(r.home_score>r.away_score)));history[away].append((date,r.game_id,int(r.away_score>r.home_score)))
for h in history.values():h.sort()
source=json.loads(src.read_text());out={'train':[],'test':[]};exc={}
for group in out:
 counts=collections.Counter()
 for base in source[group]:
  provenance=[];reason=None
  for date,gid,att in base['prior']:
   g0=byid.get(gid)
   if g0 is None or g0.final != True or pd.isna(g0.home_id) or pd.isna(g0.away_id) or str(g0.home_id)!=base['home_id'] or str(g0.away_id)==base['home_id'] or g0.start_utc.strftime('%Y-%m-%d')!=date or date>=base['date']:
    reason='invalid_prior_game';break
   opponent=str(g0.away_id);hist=history[opponent];i=bisect.bisect_left(hist,(date,''));earlier=hist[:i]
   if not earlier:reason='no_prior_opponent_results';break
   wins=sum(item[2] for item in earlier);fraction=(wins+1)/(len(earlier)+2)
   provenance.append({'game_id':gid,'date':date,'opponent':opponent,'earlier_games':earlier,'wins':wins,'n':len(earlier),'fraction':fraction})
  if reason:counts[reason]+=1;continue
  r=dict(base);r['opponent_records']=provenance;r['u']=sum(x['fraction'] for x in provenance)/len(provenance)-.5;out[group].append(r)
 exc[group]=dict(counts)
def design(rows,extra):
 x=np.array([r['attendance']/10000 for r in rows]);z=np.array([r['visitor_attendance']/10000 for r in rows]);s=np.array([r['host_crowd_sd']/10000 for r in rows]);u=np.array([r['u'] for r in rows]);return np.column_stack([np.ones(len(rows)),x,z,s,u,s*z]+([u*s*z] if extra else []))
def fit(rows,extra):
 a=design(rows,extra);y=np.array([r['y'] for r in rows]);off=logit([r['mid'] for r in rows])
 def obj(b):
  t=off+a@b;return float(np.logaddexp(0,t).sum()-y@t+.5*b@b)
 def jac(b):return a.T@(expit(off+a@b)-y)+b
 opt=minimize(obj,np.zeros(a.shape[1]),jac=jac,method='BFGS',tol=1e-10);norm=float(np.linalg.norm(jac(opt.x)))
 if norm>=1e-6:raise RuntimeError(f'gradient {norm}')
 return opt.x,norm
def losses(p,y):
 q=np.clip(p,.001,.999);return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
res={'source_sha256':hashes,'exclusions':exc}
for group,rows in out.items():res[group]={'n':len(rows),'games':len({r['game_id'] for r in rows}),'dates':sorted({r['date'] for r in rows}),'hits':sum(r['y'] for r in rows)}
train,test=out['train'],out['test']
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train):
 bc,gc=fit(train,True);ba,ga=fit(train,False);res['fit']={'candidate':bc.tolist(),'comparator':ba.tolist(),'candidate_grad':gc,'comparator_grad':ga};off=logit([r['mid'] for r in test]);y=np.array([r['y'] for r in test]);pred={'candidate':expit(off+design(test,True)@bc),'comparator':expit(off+design(test,False)@ba),'mid':np.array([r['mid'] for r in test]),'ask':np.array([r['ask'] for r in test])};scores={};res['metrics']={};res['candidate_minus']={}
 for name,p in pred.items():
  scores[name]=losses(p,y);res['metrics'][name]={'mean_p':float(p.mean()),'brier':float(scores[name][0].mean()),'logloss':float(scores[name][1].mean())}
 for r,p,q in zip(test,pred['candidate'],pred['comparator']):r['candidate']=float(p);r['comparator']=float(q)
 for name in ('comparator','mid','ask'):
  db=scores['candidate'][0]-scores[name][0];dl=scores['candidate'][1]-scores[name][1];item={'brier':float(db.mean()),'logloss':float(dl.mean())};dates=res['test']['dates']
  if len(dates)>=10:
   groups=[np.array([i for i,r in enumerate(test) if r['date']==d]) for d in dates];rng=np.random.default_rng(186);arr=[]
   for _ in range(10000):
    ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);arr.append([db[ix].mean(),dl[ix].mean()])
   item['ci95']=np.quantile(arr,[.025,.975],axis=0).tolist()
  res['candidate_minus'][name]=item
 res['median_opponent_fraction']=float(np.median([r['u']+.5 for r in test]))
else:res['fit']='insufficient data'
(D/'cohort.json').write_text(json.dumps(out,separators=(',',':'))+'\n');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))

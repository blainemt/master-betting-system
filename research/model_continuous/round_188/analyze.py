#!/usr/bin/env python3
import collections, hashlib, io, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
files = {'source': D.parent/'round_187/cohort.json', 'games': ROOT/'data/cbb/games.parquet', 'participation': ROOT/'data/cbb/participation.parquet'}
blobs = {k: p.read_bytes() for k,p in files.items()}
hashes = {k: hashlib.sha256(v).hexdigest() for k,v in blobs.items()}
for k in ('games','participation'): (D/(k+'_snapshot.parquet')).write_bytes(blobs[k])
src=json.loads(blobs['source'])
g=pd.read_parquet(io.BytesIO(blobs['games']),columns=['game_id','start_utc','final','home_id','away_id'])
def key(v):
 if pd.isna(v): return None
 try: return str(int(v))
 except (ValueError,TypeError,OverflowError): return None
for col in ('game_id','home_id','away_id'): g[col]=g[col].map(key)
g['date']=pd.to_datetime(g.start_utc,utc=True,errors='coerce').dt.strftime('%Y-%m-%d')
dups=set(g.loc[g.game_id.duplicated(False),'game_id']); g=g[~g.game_id.isin(dups) & g.game_id.notna()]
valid={}; history=collections.defaultdict(list)
for r in g.itertuples():
 if r.final != True or not r.date or pd.isna(r.date) or not r.home_id or not r.away_id or r.home_id==r.away_id: continue
 valid[r.game_id]=r
 for team in (r.home_id,r.away_id): history[team].append((r.date,r.game_id))
for v in history.values():v.sort()
p=pd.read_parquet(io.BytesIO(blobs['participation']),columns=['game_id','team_id','athlete_id','minutes'])
for c in ('game_id','team_id','athlete_id'):p[c]=p[c].map(key)
p['minutes']=pd.to_numeric(p.minutes,errors='coerce')
p=p[p.game_id.notna() & p.team_id.notna() & p.athlete_id.notna() & np.isfinite(p.minutes) & (p.minutes>0)]
boxes={}
for k,z in p.groupby(['game_id','team_id'],sort=False):
 if len(z)>=5 and not z.athlete_id.duplicated().any():boxes[k]={a:float(m) for a,m in zip(z.athlete_id,z.minutes)}
out={}; excluded={};
for split,rows in src.items():
 out[split]=[]; counts=collections.Counter()
 for row in rows:
  h=int(row['h']);new=dict(row);new['q']=0.0;new['box_features']=None
  if h:
   meet=max(row['meetings'],key=lambda v:(v[0],int(v[1])))
   gid=str(meet[1]); m=valid.get(gid); target=valid.get(row['game_id']); home=row['home_id'];away=row['away_id']
   if not m or not target or m.date!=meet[0] or m.date>=row['date'] or {m.home_id,m.away_id}!={home,away} or (target.home_id,target.away_id)!=(home,away) or target.date!=row['date']:
    counts['invalid_identity']+=1;continue
   details={};failed=False
   for team,label in ((home,'home'),(away,'away')):
    earlier=[t for t in history[team] if t[0]<row['date']]
    if not earlier:counts['missing_prior_game']+=1;failed=True;break
    date,latest=earlier[-1];old=boxes.get((gid,team));recent=boxes.get((latest,team))
    if old is None or recent is None:counts['missing_or_invalid_box']+=1;failed=True;break
    share=sum(minutes for athlete,minutes in recent.items() if athlete in old)/sum(recent.values())
    details[label]={'team_id':team,'meeting_id':gid,'latest_game_id':latest,'latest_date':date,'meeting_athletes':sorted(old),'latest_minutes':recent,'share':share}
   if failed:continue
   new['box_features']=details;new['q']=details['home']['share']-details['away']['share']
  out[split].append(new)
 excluded[split]=dict(counts)

def design(rows,candidate):
 return np.array([[1.,r['h']]+([r['q']] if candidate else []) for r in rows])
def fit(rows,candidate):
 X=design(rows,candidate);y=np.array([r['y'] for r in rows]);o=logit([r['mid'] for r in rows])
 def obj(b):return float(np.logaddexp(0,o+X@b).sum()-y@(o+X@b)+.5*b@b)
 def grad(b):return X.T@(expit(o+X@b)-y)+b
 z=minimize(obj,np.zeros(X.shape[1]),jac=grad,method='BFGS',tol=1e-10);gn=float(np.linalg.norm(grad(z.x)))
 if gn>=1e-6:raise RuntimeError('failed gradient '+str(gn))
 return z.x,gn
def losses(p,y):
 q=np.clip(p,.001,.999);return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
res={'sha256':hashes,'exclusions':excluded}
for split,rows in out.items():
 q=[r['q'] for r in rows if r['h']];res[split]={'n':len(rows),'games':len(set(r['game_id'] for r in rows)),'dates':sorted(set(r['date'] for r in rows)),'hits':sum(r['y'] for r in rows),'meeting':len(q),'no_meeting':len(rows)-len(q),'median_q_meeting':float(np.median(q)) if q else None}
train,test=out['train'],out['test'];q=[r['q'] for r in train if r['h']]
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train) and 0<sum(r['h'] for r in train)<len(train) and len(set(q))>1:
 b1,g1=fit(train,True);b0,g0=fit(train,False);res['fit']={'candidate':b1.tolist(),'comparator':b0.tolist(),'candidate_gradient_norm':g1,'comparator_gradient_norm':g0}
 y=np.array([r['y'] for r in test]);offset=logit([r['mid'] for r in test]);ps={'candidate':expit(offset+design(test,True)@b1),'comparator':expit(offset+design(test,False)@b0),'mid':np.array([r['mid'] for r in test]),'ask':np.array([r['ask'] for r in test])}
 scores={};res['metrics']={}
 for name,pred in ps.items():
  scores[name]=losses(pred,y);res['metrics'][name]={'mean_p':float(pred.mean()),'brier':float(scores[name][0].mean()),'logloss':float(scores[name][1].mean())}
 for r,pc,p0 in zip(test,ps['candidate'],ps['comparator']):r['candidate']=float(pc);r['comparator']=float(p0)
 res['candidate_minus']={}
 for name in ('comparator','ask'):
  db=scores['candidate'][0]-scores[name][0];dl=scores['candidate'][1]-scores[name][1];v={'brier':float(db.mean()),'logloss':float(dl.mean())};dates=res['test']['dates']
  if len(dates)>=10:
   groups=[np.array([i for i,r in enumerate(test) if r['date']==d]) for d in dates];rng=np.random.default_rng(188);draw=[]
   for _ in range(10000):
    ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draw.append((db[ix].mean(),dl[ix].mean()))
   quant=np.quantile(draw,[.025,.975],axis=0);v.update(brier_ci95=quant[:,0].tolist(),logloss_ci95=quant[:,1].tolist())
  res['candidate_minus'][name]=v
else:res['fit']='insufficient eligible data'
(D/'cohort.json').write_text(json.dumps(out,separators=(',',':'))+'\n');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))

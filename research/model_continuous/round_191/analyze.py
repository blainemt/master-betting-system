#!/usr/bin/env python3
import collections,hashlib,json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,logit
D=Path(__file__).resolve().parent
paths={'source':D.parent/'round_189/cohort.json','plays':D/'prior_shots.json'}
blobs={k:p.read_bytes() for k,p in paths.items()};src=json.loads(blobs['source']);plays=json.loads(blobs['plays']);cohort={};exclusions={}
for split,rows in src.items():
 cohort[split]=[];counts=collections.Counter()
 for row in rows:
  r=dict(row);r['x']=0.;r['block_x']=0.;r['shots']={'home':0,'away':0};r['encounters']=[]
  if r['h']:
   d=r['box_features']; gid=d['home']['meeting_id'];v=plays.get(gid,{})
   if 'error' in v or v.get('header_id')!=gid or set(v.get('teams',[]))!={r['home_id'],r['away_id']} or v.get('play_count',0)<=0:
    counts['missing_or_invalid_prior_plays']+=1;continue
   latest={side:set(d[side]['latest_minutes']) for side in ('home','away')};teams={'home':r['home_id'],'away':r['away_id']}
   for ev in v['blocks']:
    b=ev['block'];s=ev['previous']
    if not s or not s['shooting'] or s['scoring'] or 'miss' not in s['text'].lower() or b['period'] is None or b['clock'] is None or s['period']!=b['period'] or s['clock']!=b['clock'] or len(b['participants'])!=1 or len(s['participants'])!=1:continue
    for side,other in (('home','away'),('away','home')):
     if b['team']==teams[side] and s['team']==teams[other] and b['participants'][0] in latest[side] and s['participants'][0] in latest[other]:
      r['encounters'].append({'block_id':b['id'],'shot_id':s['id'],'block_team':side,'blocker':b['participants'][0],'shooter':s['participants'][0]})
   for e in v['shots']:
    if len(e['participants'])==1:
     for side in ('home','away'):
      if e['team']==teams[side] and e['participants'][0] in latest[side]:r['shots'][side]+=1
   home_blocks=sum(e['block_team']=='home' for e in r['encounters']);away_blocks=sum(e['block_team']=='away' for e in r['encounters'])
   r['block_x']=(home_blocks-away_blocks)/10
   r['x']=10*(home_blocks/(10+r['shots']['away'])-away_blocks/(10+r['shots']['home']))
  cohort[split].append(r);counts['included']+=1
 exclusions[split]=dict(counts)
def X(rows,candidate):return np.array([[1.,r['h'],r['q'],r['z'],r['block_x']]+([r['x']] if candidate else []) for r in rows])
def fit(rows,candidate):
 x=X(rows,candidate);y=np.array([r['y'] for r in rows]);o=logit([r['mid'] for r in rows])
 def f(b):return float(np.logaddexp(0,o+x@b).sum()-y@(o+x@b)+.5*b@b)
 def j(b):return x.T@(expit(o+x@b)-y)+b
 opt=minimize(f,np.zeros(x.shape[1]),jac=j,method='BFGS',tol=1e-10);g=float(np.linalg.norm(j(opt.x)))
 if g>=1e-6:raise RuntimeError(f'gradient {g}')
 return opt.x,g
def loss(p,y):
 q=np.clip(p,.001,.999);return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
res={'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in blobs.items()},'exclusions':exclusions,'splits':{}}
for split,rows in cohort.items():
 res['splits'][split]={'n':len(rows),'games':len({r['game_id'] for r in rows}),'dates':sorted({r['date'] for r in rows}),'hits':sum(r['y'] for r in rows),'prior_meeting':sum(r['h'] for r in rows),'nonzero_x':sum(r['x']!=0 for r in rows),'matched_events':sum(len(r['encounters']) for r in rows),'returning_shots':sum(sum(r['shots'].values()) for r in rows),'x_values':sorted(set(r['x'] for r in rows))}
train,test=cohort['train'],cohort['test']
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train) and len({r['x'] for r in train})>=2:
 b0,g0=fit(train,False);b1,g1=fit(train,True);res['fit']={'comparator':b0.tolist(),'candidate':b1.tolist(),'comparator_gradient_norm':g0,'candidate_gradient_norm':g1}
 y=np.array([r['y'] for r in test]);o=logit([r['mid'] for r in test]);ps={'comparator':expit(o+X(test,False)@b0),'candidate':expit(o+X(test,True)@b1),'mid':np.array([r['mid'] for r in test]),'ask':np.array([r['ask'] for r in test])};scores={k:loss(p,y) for k,p in ps.items()}
 res['metrics']={k:{'mean_p':float(p.mean()),'brier':float(scores[k][0].mean()),'logloss':float(scores[k][1].mean())} for k,p in ps.items()}
 for r,a,b in zip(test,ps['comparator'],ps['candidate']):r['comparator_191']=float(a);r['candidate_191']=float(b)
 res['candidate_minus']={}
 for name in ('comparator','ask'):
  db=scores['candidate'][0]-scores[name][0];dl=scores['candidate'][1]-scores[name][1];v={'brier':float(db.mean()),'logloss':float(dl.mean())};dates=res['splits']['test']['dates']
  if len(dates)>=10:
   groups=[np.array([i for i,r in enumerate(test) if r['date']==d]) for d in dates];rng=np.random.default_rng(191);draw=[]
   for _ in range(10000):
    ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draw.append([db[ix].mean(),dl[ix].mean()])
   q=np.quantile(draw,[.025,.975],axis=0);v.update(brier_ci95=q[:,0].tolist(),logloss_ci95=q[:,1].tolist())
  res['candidate_minus'][name]=v
else:res['fit']='insufficient eligible data'
(D/'cohort.json').write_text(json.dumps(cohort,separators=(',',':'))+'\n');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))

#!/usr/bin/env python3
import collections,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
D=Path('research/model_continuous/round_192');M=json.loads(Path('research/model_continuous/round_26/results.json').read_text())['inputs_sha256']
def valid(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def loss(p,y):
 p=np.clip(p,.001,.999);return -(y*np.log(p)+(1-y)*np.log1p(-p))
rows=[]; hashes={}
for path,sha in sorted(M.items()):
 if '/days/' not in path:continue
 p=Path(path);blob=p.read_bytes();assert hashlib.sha256(blob).hexdigest()==sha;hashes[path]=sha;date=p.parent.name
 assert date<='2026-11-27'; best={}
 for i,x in enumerate(json.loads(gzip.decompress(blob))):
  prob=x.get('model_p');ask=x.get('ask');ticker=x.get('ticker')
  if x.get('grade') not in ('win','loss') or not valid(prob) or not 0<=prob<=1 or not valid(ask) or not 0<ask<1 or not isinstance(ticker,str) or not ticker:continue
  if ticker not in best or prob>best[ticker][1]['model_p']:best[ticker]=(i,x)
 for ticker,(i,x) in best.items():
  if x.get('league')!='nba' or not str(x.get('market')).startswith('PROP') or not .7<=x['model_p']<.9:continue
  bits=ticker.split('-');game='nba|'+bits[1] if len(bits)>1 and bits[1] else None
  rows.append({'source':path,'source_index':i,'date':date,'game':game,'ticker':ticker,'side':x.get('side'),'p':x['model_p'],'ask':x['ask'],'y':int(x['grade']=='win')})
train=[x for x in rows if x['date']<='2026-11-20'];test=[x for x in rows if x['date']>='2026-11-21']
def stats(a):
 if not a:return {'n':0,'games':0,'dates':0}
 return {'n':len(a),'games':len({x['game'] for x in a if x['game']}),'missing_game':sum(x['game'] is None for x in a),'dates':len({x['date'] for x in a}),'date_values':sorted({x['date'] for x in a}),'hits':sum(x['y'] for x in a),'mean_p':float(np.mean([x['p'] for x in a])),'mean_ask':float(np.mean([x['ask'] for x in a]))}
w=None
if len({x['game'] for x in train if x['game']})>=30 and len({x['y'] for x in train})==2:
 p=np.array([x['p'] for x in train]);y=np.array([x['y'] for x in train]);fun=lambda z:float(loss(.5+z*(p-.5),y).mean());opt=minimize_scalar(fun,bounds=(0,1),method='bounded',options={'xatol':1e-12});w=min([(fun(float(opt.x)),float(opt.x)),(fun(0.),0.),(fun(1.),1.)])[1]
for x in rows:x['cal']=None if w is None else .5+w*(x['p']-.5)
def score(a):
 if not a:return {}
 y=np.array([x['y'] for x in a]);p={'raw':np.array([x['p'] for x in a]),'ask':np.array([x['ask'] for x in a])}
 if w is not None:p['cal']=np.array([x['cal'] for x in a])
 losses={k:np.stack([(v-y)**2,loss(v,y)],axis=1) for k,v in p.items()};out={k:{'brier':float(z[:,0].mean()),'ll':float(z[:,1].mean())} for k,z in losses.items()}
 for k,j in [('raw','ask')]+([('cal','raw'),('cal','ask')] if w is not None else []):
  delta=losses[k]-losses[j];d={'brier':float(delta[:,0].mean()),'ll':float(delta[:,1].mean())}
  for cluster in ('game','date'):
   labs=sorted({x[cluster] for x in a if x[cluster] is not None})
   if len(labs)<2 or any(x[cluster] is None for x in a):d[cluster+'_ci']=None;continue
   sums=np.stack([delta[[i for i,x in enumerate(a) if x[cluster]==v]].sum(axis=0) for v in labs]);sizes=np.array([sum(x[cluster]==v for x in a) for v in labs]);rng=np.random.default_rng(192);pick=rng.integers(len(labs),size=(10000,len(labs)));boot=sums[pick].sum(axis=1)/sizes[pick].sum(axis=1)[:,None];d[cluster+'_ci']=np.quantile(boot,[.025,.975],axis=0).T.tolist()
  out[k+'_minus_'+j]=d
 return out
res={'source_sha256':hashes,'train':stats(train),'test':stats(test),'w':w,'scores':score(test),'buckets':{name:stats([x for x in test if lo<=x['p']<hi]) for name,lo,hi in [('70–80%',.7,.8),('80–90%',.8,.9)]}}
(D/'prop_cohort.json').write_text(json.dumps(rows,indent=2)+'\n');(D/'prop_results.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))

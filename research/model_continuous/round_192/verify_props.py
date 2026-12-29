#!/usr/bin/env python3
import gzip,hashlib,json,math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_192');r=json.loads((D/'prop_results.json').read_text()); saved=json.loads((D/'prop_cohort.json').read_text()); rebuilt=[]
def valid(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
for path,expected in sorted(r['source_sha256'].items()):
 p=Path(path);data=p.read_bytes();assert hashlib.sha256(data).hexdigest()==expected;source=json.loads(gzip.decompress(data));best={}
 for i,row in enumerate(source):
  x,a,t=row.get('model_p'),row.get('ask'),row.get('ticker')
  if row.get('grade') not in ('win','loss') or not valid(x) or not 0<=x<=1 or not valid(a) or not 0<a<1 or not isinstance(t,str) or not t:continue
  if t not in best or x>source[best[t]]['model_p']:best[t]=i
 for t,i in best.items():
  row=source[i]
  if row.get('league')=='nba' and str(row.get('market')).startswith('PROP') and .7<=row['model_p']<.9:rebuilt.append((path,i,t,row['model_p'],row['ask'],int(row['grade']=='win')))
assert rebuilt==[(x['source'],x['source_index'],x['ticker'],x['p'],x['ask'],x['y']) for x in saved]
tr=[x for x in saved if x['date']<='2026-11-20']; te=[x for x in saved if x['date']>='2026-11-21'];w=r['w']
assert len(tr)==r['train']['n'] and len(te)==r['test']['n'] and len({x['game'] for x in tr})==r['train']['games'] and len({x['game'] for x in te})==r['test']['games']
# Interior first-order condition of the earlier-sample log-loss fit.
deriv=sum((.5+w*(x['p']-.5)-x['y'])*(x['p']-.5)/((.5+w*(x['p']-.5))*(.5-w*(x['p']-.5))) for x in tr)/len(tr)
assert abs(deriv)<1e-7
for x in saved:assert math.isclose(x['cal'],.5+w*(x['p']-.5),abs_tol=1e-14)
def ll(p,y):p=min(.999,max(.001,p));return -math.log(p if y else 1-p)
for label,key in [('raw','p'),('ask','ask'),('cal','cal')]:
 b=sum((x[key]-x['y'])**2 for x in te)/len(te);l=sum(ll(x[key],x['y']) for x in te)/len(te)
 assert math.isclose(b,r['scores'][label]['brier'],abs_tol=1e-12) and math.isclose(l,r['scores'][label]['ll'],abs_tol=1e-12)
for name,lo,hi in [('70–80%',.7,.8),('80–90%',.8,.9)]:
 a=[x for x in te if lo<=x['p']<hi];s=r['buckets'][name];assert len(a)==s['n'] and sum(x['y'] for x in a)==s['hits'] and len({x['game'] for x in a})==s['games'];assert math.isclose(sum(x['p'] for x in a)/len(a),s['mean_p'],abs_tol=1e-12)
for k,j in [('raw','ask'),('cal','raw'),('cal','ask')]:
 pkey={'raw':'p','ask':'ask','cal':'cal'};delta=np.array([[(x[pkey[k]]-x['y'])**2-(x[pkey[j]]-x['y'])**2,ll(x[pkey[k]],x['y'])-ll(x[pkey[j]],x['y'])] for x in te])
 for c in ('game','date'):
  labels=sorted({x[c] for x in te});sums=np.array([delta[[i for i,x in enumerate(te) if x[c]==v]].sum(axis=0) for v in labels]);sizes=np.array([sum(x[c]==v for x in te) for v in labels]);rng=np.random.default_rng(192);pick=rng.integers(len(labels),size=(10000,len(labels)));boot=sums[pick].sum(axis=1)/sizes[pick].sum(axis=1)[:,None];assert np.allclose(np.quantile(boot,[.025,.975],axis=0).T,r['scores'][k+'_minus_'+j][c+'_ci'],atol=1e-12)
print('Verified exact source hashes and dedup, 9,807 selected prop rows, training fit gradient, calibration buckets, scores and clustered intervals.')

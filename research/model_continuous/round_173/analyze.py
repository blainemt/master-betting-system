#!/usr/bin/env python3
import collections, gzip, hashlib, json, math
from pathlib import Path
D=Path(__file__).resolve().parent
source=D.parent/'round_25/cohort.json.gz'
raw=json.load(gzip.open(source,'rt'))['legs']
valid=[]
for x in raw:
 if x['date'] >= '2026-11-29': continue
 if x['series'] not in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'): continue
 t=x['ticker'].split('-')
 if len(t)!=4 or t[0]!=x['series'] or not t[-1].isdigit() or int(t[-1])<=0: continue
 if x['side'] not in ('yes','no') or x['y'] not in (0,1): continue
 if any(not isinstance(x[z],(int,float)) or not math.isfinite(x[z]) or not 0<x[z]<1 for z in ('p','ask')): continue
 valid.append(x)
counts=collections.Counter((x['date'],x['ticker']) for x in valid)
valid=[x for x in valid if counts[(x['date'],x['ticker'])]==1]
groups=collections.defaultdict(list)
for x in valid: groups[(x['date'],x['game'],x['player'])].append(x)
def yes_p(x): return x['p'] if x['side']=='yes' else 1-x['p']
def yes_y(x): return x['y'] if x['side']=='yes' else 1-x['y']
def k(x): return int(x['ticker'].split('-')[-1])
pairs=[]
for key, rows in sorted(groups.items()):
 pra={k(x):x for x in rows if x['series']=='KXNBAPRA'}
 for s in ('KXNBAPTS','KXNBAREB','KXNBAAST'):
  comp={k(x):x for x in rows if x['series']==s}
  for m in sorted(set(pra)&set(comp)):
   for low in sorted(j for j in comp if j<m):
    a,b,c=comp[low],comp[m],pra[m]
    rawbound=yes_p(a)-yes_p(b); q0=yes_p(a)*(1-yes_p(c)); q1=min(q0,max(0,rawbound))
    pairs.append({'key':list(key),'series':s,'k':low,'m':m,'low':a,'high':b,'pra':c,'q0':q0,'bound':rawbound,'q1':q1,'y':yes_y(a)*(1-yes_y(c))})
legs={}
for row in pairs:
 for z in ('low','high','pra'):
  x=row[z]; legs[(x['date'],x['ticker'],x['side'])]=x
legs=list(legs.values())
def metric(rows,p,y):
 if not rows:return None
 probs=[p(x) for x in rows]; ys=[y(x) for x in rows]; n=len(rows)
 return {'n':n,'mean_p':sum(probs)/n,'hits':sum(ys),'brier':sum((p-y)**2 for p,y in zip(probs,ys))/n,'log_loss':sum(-y*math.log(max(.001,min(.999,p)))-(1-y)*math.log(1-max(.001,min(.999,p))) for p,y in zip(probs,ys))/n}
res={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'n_pairs':len(pairs),'n_legs':len(legs),'n_games':len({(x['date'],x['game']) for x in legs}),'dates':sorted({x['date'] for x in legs}),'n_player_games':len({(x['date'],x['game'],x['player']) for x in legs}),'pairs_by_series':dict(collections.Counter(x['series'] for x in pairs)),'negative_bounds':sum(x['bound']<0 for x in pairs),'changed_pairs':sum(x['q1']<x['q0']-1e-12 for x in pairs),'model':metric(legs,lambda x:x['p'],lambda x:x['y']),'ask':metric(legs,lambda x:x['ask'],lambda x:x['y']),'independence':metric(pairs,lambda x:x['q0'],lambda x:x['y']),'capped':metric(pairs,lambda x:x['q1'],lambda x:x['y'])}
(D/'cohort.json').write_text(json.dumps({'pairs':pairs,'legs':legs},indent=2)+'\n')
(D/'results.json').write_text(json.dumps(res,indent=2)+'\n')
print(json.dumps(res,indent=2))

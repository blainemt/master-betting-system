#!/usr/bin/env python3
import collections, hashlib, json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
src=D.parent/'round_173/cohort.json'
pairs=json.loads(src.read_text())['pairs']
train=[x for x in pairs if x['key'][0]<='2026-11-25']
test=[x.copy() for x in pairs if x['key'][0]=='2026-11-27']
def yesp(x): return x['p'] if x['side']=='yes' else 1-x['p']
def yesy(x): return x['y'] if x['side']=='yes' else 1-x['y']
def gap(r): return max(0,yesp(r['low'])-yesp(r['high']))
def interval(r): return yesy(r['low'])-yesy(r['high'])
def sides(rows):
 out={}
 for r in rows:
  for k in ('low','high','pra'):
   x=r[k]; key=(x['date'],x['ticker'],x['side'])
   if key in out: assert out[key]==x
   out[key]=x
 return list(out.values())
assert train and test and all(interval(r) in (0,1) for r in train+test)
x=np.array([gap(r) for r in train]); y=np.array([interval(r) for r in train]); bounds=sorted({0.,3.,*(1/v for v in x if v>1/3)})
def loss(a): return float(np.mean((np.minimum(1,a*x)-y)**2))
candidates=bounds[:]
for lo,hi in zip(bounds,bounds[1:]):
 mask=x*(lo+hi)/2<1; den=float(np.dot(x[mask],x[mask]))
 if den: candidates.append(float(np.clip(np.dot(x[mask],y[mask])/den,lo,hi)))
a=min(candidates,key=lambda c:(loss(c),c))
def metric(p,y):
 p=np.asarray(p); y=np.asarray(y); pc=np.clip(p,.001,.999)
 return {'n':len(y),'hits':int(sum(y)),'mean_p':float(np.mean(p)),'brier':float(np.mean((p-y)**2)),'log_loss':float(np.mean(-y*np.log(pc)-(1-y)*np.log1p(-pc)))}
for r in test:
 r['interval_y']=interval(r); r['mass']=min(1,a*gap(r)); r['candidate']=min(r['q0'],r['mass'])
b=sides(test); tr=sides(train)
result={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'train':{'pairs':len(train),'legs':len(tr),'games':len({(x['date'],x['game']) for x in tr}),'dates':sorted({x['date'] for x in tr}),'interval_hits':int(sum(interval(r) for r in train)),'coefficient':a,'interval_brier':loss(a),'interval_brier_unscaled':loss(1),'breakpoints':len(bounds)},'test':{'pairs':len(test),'legs':len(b),'games':len({(x['date'],x['game']) for x in b}),'player_games':len({(x['date'],x['game'],x['player']) for x in b}),'dates':sorted({x['date'] for x in b}),'series':dict(collections.Counter(r['series'] for r in test)),'ordering_failures':sum(yesp(r['low'])<yesp(r['high']) for r in test),'interval_grade_failures':sum(interval(r) not in (0,1) for r in test),'pra_constraint_failures':sum(yesy(r['high'])==1 and yesy(r['pra'])==0 for r in test),'changed_vs_original_cap':sum(abs(r['candidate']-r['q1'])>1e-12 for r in test),'joint':{k:metric([r[k] for r in test],[r['y'] for r in test]) for k in ('q0','q1','candidate')},'interval':{k:metric([f(r) for r in test],[r['interval_y'] for r in test]) for k,f in [('original',gap),('fitted',lambda r:r['mass'])]},'sides':{k:metric([r[k] for r in b],[r['y'] for r in b]) for k in ('p','ask')}}}
(D/'cohort.json').write_text(json.dumps({'train_pairs':train,'test_pairs':test,'test_legs':b},separators=(',',':'))+'\n')
(D/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))

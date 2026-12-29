#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
D=Path(__file__).resolve().parent
src=D.parent/'round_173/cohort.json'
data=json.loads(src.read_text())
train=[r for r in data['pairs'] if r['key'][0] <= '2026-11-25']
test=[r for r in data['pairs'] if r['key'][0] == '2026-11-27']
def legs(rows):
 d={}
 for r in rows:
  for s in ('low','high','pra'):
   x=r[s]; key=(x['date'],x['ticker'],x['side'])
   if key in d: assert d[key]==x
   d[key]=x
 return list(d.values())
a,b=legs(train),legs(test)
assert train and test and a and b
w=max(0,min(1,1-4*sum((x['p']-x['y'])**2 for x in a)/len(a)))
def yp(x): return x['p'] if x['side']=='yes' else 1-x['p']
def adj(p): return .5+w*(p-.5)
def metric(probs,ys):
 assert len(probs)==len(ys) and len(ys)>0
 clip=lambda p:max(.001,min(.999,p))
 return {'n':len(ys),'mean_p':sum(probs)/len(ys),'hits':sum(ys),'brier':sum((p-y)**2 for p,y in zip(probs,ys))/len(ys),'log_loss':sum(-y*math.log(clip(p))-(1-y)*math.log1p(-clip(p)) for p,y in zip(probs,ys))/len(ys)}
for r in test:
 pl,ph,pp=(adj(yp(r[z])) for z in ('low','high','pra'))
 r['q2']=min(pl*(1-pp),max(0,pl-ph))
ys=[r['y'] for r in test]
scores={z:metric([r[z] for r in test],ys) for z in ('q0','q1','q2')}
ys2=[x['y'] for x in b]
sides={'model':metric([x['p'] for x in b],ys2),'weighted':metric([adj(x['p']) for x in b],ys2),'ask':metric([x['ask'] for x in b],ys2)}
res={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'training':{'pairs':len(train),'legs':len(a),'dates':sorted({x['date'] for x in a}),'games':len({(x['date'],x['game']) for x in a}),'model_brier':sum((x['p']-x['y'])**2 for x in a)/len(a),'weight':w},'test':{'pairs':len(test),'legs':len(b),'dates':sorted({x['date'] for x in b}),'games':len({(x['date'],x['game']) for x in b}),'player_games':len({(x['date'],x['game'],x['player']) for x in b}),'series':dict(collections.Counter(r['series'] for r in test)),'negative_bounds':sum(r['bound']<0 for r in test),'changed':sum(abs(r['q2']-r['q1'])>1e-12 for r in test),'joint':scores,'sides':sides}}
(D/'cohort.json').write_text(json.dumps({'training_legs':a,'test_legs':b,'test_pairs':test},separators=(',',':'))+'\n')
(D/'results.json').write_text(json.dumps(res,indent=2)+'\n')
print(json.dumps(res,indent=2))

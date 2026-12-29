#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit
D=Path(__file__).resolve().parent
src=D.parent/'round_173/cohort.json'
data=json.loads(src.read_text())
train=[r for r in data['pairs'] if r['key'][0]<='2026-11-25']
test=[r.copy() for r in data['pairs'] if r['key'][0]=='2026-11-27']
def legs(rows):
    out={}
    for r in rows:
        for z in ('low','high','pra'):
            x=r[z]; key=(x['date'],x['ticker'],x['side'])
            if key in out: assert out[key]==x
            out[key]=x
    return list(out.values())
a,b=legs(train),legs(test)
assert a and b and test
p=np.array([x['p'] for x in a]); y=np.array([x['y'] for x in a]); lp=logit(np.clip(p,.001,.999))
def loss(t):
    z=expit(t*lp)
    return float(np.mean(-y*np.log(z)-(1-y)*np.log1p(-z)))
fit=minimize_scalar(loss,bounds=(.1,10),method='bounded',options={'xatol':1e-12})
assert fit.success and .1<=fit.x<=10
slope=float(fit.x)
w=max(0,min(1,1-4*np.mean((p-y)**2)))
def endpoint(x): return float(expit(slope*logit(np.clip(x,.001,.999))))
def uniform(x): return .5+w*(x-.5)
def yp(x): return x['p'] if x['side']=='yes' else 1-x['p']
def score(p,y):
    p=np.array(p); y=np.array(y); c=np.clip(p,.001,.999)
    return {'n':len(y),'hits':int(sum(y)),'mean_p':float(np.mean(p)),'brier':float(np.mean((p-y)**2)),'log_loss':float(np.mean(-y*np.log(c)-(1-y)*np.log1p(-c)))}
for r in test:
    lo,hi,pra=(uniform(yp(r[z])) for z in ('low','high','pra'))
    r['q2']=min(lo*(1-pra),max(0,lo-hi))
    lo,hi,pra=(endpoint(yp(r[z])) for z in ('low','high','pra'))
    r['q3']=min(lo*(1-pra),max(0,lo-hi))
joint={k:score([r[k] for r in test],[r['y'] for r in test]) for k in ('q1','q2','q3')}
sides={k:score([fn(x) for x in b],[x['y'] for x in b]) for k,fn in [('model',lambda x:x['p']),('uniform',lambda x:uniform(x['p'])),('endpoint',lambda x:endpoint(x['p'])),('ask',lambda x:x['ask'])]}
result={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'train':{'pairs':len(train),'legs':len(a),'games':len({(x['date'],x['game']) for x in a}),'dates':sorted({x['date'] for x in a}),'slope':slope,'fit_success':bool(fit.success),'train_log_loss':loss(slope),'boundary_losses':[loss(.1),loss(10)],'uniform_weight':float(w)},'test':{'pairs':len(test),'legs':len(b),'games':len({(x['date'],x['game']) for x in b}),'player_games':len({(x['date'],x['game'],x['player']) for x in b}),'dates':sorted({x['date'] for x in b}),'series':dict(collections.Counter(r['series'] for r in test)),'ordering_failures':sum(yp(r['low'])<yp(r['high']) for r in test),'changed_vs_q1':int(sum(abs(r['q3']-r['q1'])>1e-12 for r in test)),'changed_vs_q2':int(sum(abs(r['q3']-r['q2'])>1e-12 for r in test)),'joint':joint,'sides':sides}}
(D/'cohort.json').write_text(json.dumps({'training_legs':a,'test_legs':b,'test_pairs':test},separators=(',',':'))+'\n')
(D/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))

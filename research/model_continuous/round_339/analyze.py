import collections, datetime, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_339')
A=Path('research/model_continuous/round_338/rows.jsonl')
B=Path('research/model_continuous/round_313/rows.jsonl')
def load(p):
 with p.open() as f: return [json.loads(line) for line in f]
def time(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def good(x): return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x) and x>=0
def sigmoid(x): return 1/(1+math.exp(-x))
a,b=load(A),load(B); base={r['ticker']:r for r in b}
assert len(base)==len(b) and len({r['ticker'] for r in a})==len(a)
rows=[]
for r in a:
 t=base[r['ticker']]; q=r['snapshots']; assert len(q)==3
 assert all(r[k]==t[k] for k in ('ticker','game','date','family','p','ask','y'))
 times=[time(x['observed_at']) for x in q]
 assert times[0]<times[1]<times[2]==time(t['observed_at'])<time(t['start_utc'])<time(t['settlement_ts'])
 for x in q:
  assert x['ticker']==r['ticker'] and str(x['game_id'])==r['game'] and x['family']==r['family'] and x['side']=='yes' and x['market_status']=='active' and time(x['start_utc'])==time(t['start_utc'])
  vals=[x[k] for k in ('yes_bid','yes_ask','yes_bid_size','yes_ask_size')]
  assert all(good(v) for v in vals) and vals[0]<=vals[1]<=1 and vals[2]+vals[3]>0
 assert q[-1]['yes_ask']==r['ask'] and q[-1]['model_p']==r['p'] and 0<r['p']<1 and r['y'] in (0,1)
 m=[(x['yes_bid']+x['yes_ask'])/2 for x in q]; I=[(x['yes_bid_size']-x['yes_ask_size'])/(x['yes_bid_size']+x['yes_ask_size']) for x in q]
 d=m[2]-m[0]; v=(m[1]-m[0]) if (m[1]-m[0])*(m[2]-m[1])<0 else 0.
 s=math.copysign(min(abs(x) for x in I),I[0]) if I[0]*I[1]>0 and I[1]*I[2]>0 else 0.
 z=math.log(r['p']/(1-r['p']))+0.5*d+0.05*I[2]+0.5*v
 rows.append({**{k:r[k] for k in ('ticker','game','date','family','p','ask','y')},'midpoints':m,'imbalances':I,'d':d,'v':v,'s':s,'interaction':v*s,'control':sigmoid(z),'plus':sigmoid(z+0.5*v*s),'minus':sigmoid(z-0.5*v*s)})
def score(sub):
 games=sorted({r['game'] for r in sub}); y=np.array([r['y'] for r in sub]); losses={}; metrics={}
 for k in ('p','ask','control','plus','minus'):
  p=np.array([r[k] for r in sub]); c=np.clip(p,.001,.999)
  losses[k]=np.column_stack(((p-y)**2,-y*np.log(c)-(1-y)*np.log1p(-c)))
  metrics[k]={'mean_p':float(p.mean()),'brier':float(losses[k][:,0].mean()),'logloss':float(losses[k][:,1].mean())}
 ids=np.array([r['game'] for r in sub]); groups=[np.flatnonzero(ids==g) for g in games]; rng=np.random.default_rng(339)
 draws=[np.concatenate([groups[i] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
 pairs={}
 for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  diff=losses[a]-losses[b]; ci=np.quantile([diff[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0) if draws else None
  pairs[a+'-'+b]={'brier':float(diff[:,0].mean()),'logloss':float(diff[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
 return {'n':len(sub),'games':len(games),'dates':len({r['date'] for r in sub}),'hits':sum(r['y'] for r in sub),'reversal_n':sum(r['v']!=0 for r in sub),'persistent_n':sum(r['s']!=0 for r in sub),'interaction_n':sum(r['interaction']!=0 for r in sub),'metrics':metrics,'paired':pairs}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
res={'prereg_commit':'27e6e4c05','sha256':{str(p):sha(p) for p in (A,B,D/'PREREG.md')},'source_sides':len(a),'scored_sides':len(rows),'results':{k:score([r for r in rows if k=='all' or r['family']==k]) for k in ('all','spread','total')}}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows)); (D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps(res,indent=2))

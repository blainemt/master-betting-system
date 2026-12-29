import collections, datetime, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_338'); S=Path('research/model_continuous/round_313/rows.jsonl'); Q=Path('research/cbb_track_2026-11-30/shadow/quotes.jsonl')
def read(p): return [json.loads(s) for s in p.open()]
def tm(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def valid(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x>=0
def sig(x): return 1/(1+math.exp(-x))
src=read(S); assert len(src)==len({r['ticker'] for r in src}); by=collections.defaultdict(list); ids={r['ticker'] for r in src}
for line in Q.open():
 q=json.loads(line)
 if q.get('ticker') in ids: by[q['ticker']].append(q)
ex=collections.Counter(); rows=[]
for r in src:
 try:
  qs=[q for q in by[r['ticker']] if tm(q['observed_at'])<=tm(r['observed_at'])]
  qs.sort(key=lambda q:tm(q['observed_at']))
  if len(qs)<3: ex['fewer_than_three_snapshots']+=1; continue
  a,b,c=qs[-3:]; ts=[tm(q['observed_at']) for q in (a,b,c)]
  if len(set(ts))!=3 or ts[-1]!=tm(r['observed_at']): ex['ambiguous_or_missing_current_time']+=1; continue
  def ok(q):
   vals=[q.get(k) for k in ('yes_bid','yes_ask','yes_bid_size','yes_ask_size')]
   return (q.get('ticker')==r['ticker'] and str(q.get('game_id'))==r['game'] and q.get('family')==r['family'] and q.get('side')=='yes' and q.get('market_status')=='active' and tm(q['start_utc'])==tm(r['start_utc']) and all(valid(v) for v in vals) and 0<=vals[0]<=vals[1]<=1 and vals[2]+vals[3]>0)
  if not all(ok(q) for q in (a,b,c)) or not ts[0]<ts[1]<ts[2]<tm(r['start_utc'])<tm(r['settlement_ts']) or c['yes_ask']!=r['ask'] or c['model_p']!=r['p'] or not 0<r['p']<1 or r['y'] not in (0,1): ex['invalid_quote_identity_timing_or_values']+=1; continue
  def rec(side):
   price='yes_'+side; size=price+'_size'
   return max(0,c[size]-b[size])/(1+a[size]) if a[price]==b[price]==c[price] and a[size]>b[size] and c[size]>b[size] else 0.
  br,ar=rec('bid'),rec('ask'); z=br-ar; d=((c['yes_bid']+c['yes_ask'])-(a['yes_bid']+a['yes_ask']))/2; base=math.log(r['p']/(1-r['p']))+.5*d+.05*z
  rows.append({**{k:r[k] for k in ('ticker','game','date','family','p','ask','y')},'snapshots':[a,b,c],'bid_recovery':br,'ask_recovery':ar,'r':z,'d':d,'interaction':d*z,'control':sig(base),'plus':sig(base+.5*d*z),'minus':sig(base-.5*d*z)})
 except (KeyError,ValueError,TypeError,OverflowError): ex['malformed_snapshot']+=1
assert len(rows)+sum(ex.values())==len(src)
def score(sub):
 games=sorted({r['game'] for r in sub}); y=np.array([r['y'] for r in sub]); losses={}; metrics={}
 for k in ('p','ask','control','plus','minus'):
  p=np.array([r[k] for r in sub]); z=np.clip(p,.001,.999); losses[k]=np.column_stack(((p-y)**2,-y*np.log(z)-(1-y)*np.log1p(-z))); metrics[k]={'mean_p':float(p.mean()),'brier':float(losses[k][:,0].mean()),'logloss':float(losses[k][:,1].mean())}
 arr=np.array([r['game'] for r in sub]); groups=[np.flatnonzero(arr==g) for g in games]; rng=np.random.default_rng(338); draws=[np.concatenate([groups[i] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
 pairs={}
 for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  v=losses[a]-losses[b]; ci=np.quantile([v[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0) if draws else None
  pairs[a+'-'+b]={'brier':float(v[:,0].mean()),'logloss':float(v[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
 return {'n':len(sub),'games':len(games),'dates':len({r['date'] for r in sub}),'hits':sum(r['y'] for r in sub),'bid_recovery_n':sum(r['bid_recovery']>0 for r in sub),'ask_recovery_n':sum(r['ask_recovery']>0 for r in sub),'nonzero_interaction':sum(r['interaction']!=0 for r in sub),'metrics':metrics,'paired':pairs}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
res={'prereg_commit':'7458c19ce','sha256':{str(p):sha(p) for p in (S,Q,D/'PREREG.md')},'source_sides':len(src),'exclusions':dict(ex),'results':{k:score([r for r in rows if k=='all' or r['family']==k]) for k in ('all','spread','total') if any(k=='all' or r['family']==k for r in rows)}}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows)); (D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n'); print(json.dumps(res,indent=2))

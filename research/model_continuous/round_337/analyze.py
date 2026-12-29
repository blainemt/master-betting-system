import collections, datetime, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_337'); R=Path('research/model_continuous/round_313/rows.jsonl'); Q=Path('research/model_continuous/round_313/quote_receipts.jsonl')
def read(p): return [json.loads(x) for x in p.read_text().splitlines()]
def valid(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x>=0
def t(x): return datetime.datetime.fromisoformat(x.replace('Z','+00:00'))
def sig(x): return 1/(1+math.exp(-x))
source=read(R); receipts=read(Q); by=collections.defaultdict(list)
for q in receipts: by[q['ticker']].append(q)
assert len({r['ticker'] for r in source})==len(source)
ex=collections.Counter(); rows=[]
for r in source:
 q=by[r['ticker']]
 if len(q)!=1: ex['missing_or_duplicate_receipts']+=1; continue
 a,b=q[0]['prior'],q[0]['current']
 if not (a['ticker']==b['ticker']==r['ticker'] and str(a['game_id'])==str(b['game_id'])==r['game'] and a['family']==b['family']==r['family'] and a['side']==b['side']=='yes' and a['market_status']==b['market_status']=='active' and a['observed_at']==r['prior_at'] and b['observed_at']==r['observed_at'] and a['start_utc']==b['start_utc']==r['start_utc'] and t(a['observed_at'])<t(b['observed_at'])<t(r['start_utc'])<t(r['settlement_ts']) and a['yes_bid']==r['prior_bid'] and a['yes_ask']==r['prior_ask'] and b['yes_bid']==r['current_bid'] and b['yes_ask']==r['ask'] and b['model_p']==r['p']): ex['identity_or_timing_or_value']+=1; continue
 vals=[a.get(k) for k in ('yes_bid','yes_ask','yes_bid_size','yes_ask_size','volume')]+[b.get(k) for k in ('yes_bid','yes_ask','yes_bid_size','yes_ask_size','volume')]
 if not all(valid(x) for x in vals) or a['yes_bid_size']+a['yes_ask_size']<=0 or b['yes_bid_size']+b['yes_ask_size']<=0 or b['volume']<a['volume'] or a['yes_bid']>a['yes_ask'] or b['yes_bid']>b['yes_ask'] or not 0<r['p']<1 or not 0<=r['ask']<=1 or r['y'] not in (0,1): ex['invalid_numeric_or_volume']+=1; continue
 volume=b['volume']>a['volume']; B=max(0,a['yes_bid_size']-b['yes_bid_size'])/(1+b['yes_bid_size']+a['yes_bid_size']) if volume and b['yes_bid']==a['yes_bid'] else 0.; A=max(0,a['yes_ask_size']-b['yes_ask_size'])/(1+b['yes_ask_size']+a['yes_ask_size']) if volume and b['yes_ask']==a['yes_ask'] else 0.; g=A-B; d=(b['yes_bid']+b['yes_ask']-a['yes_bid']-a['yes_ask'])/2; x=math.log(r['p']/(1-r['p']))+.5*d+.05*g
 rows.append({**{k:r[k] for k in ('ticker','game','date','family','p','ask','y')},'volume_positive':volume,'bid_depletion':B,'ask_depletion':A,'g':g,'d':d,'interaction':d*g,'control':sig(x),'plus':sig(x+.5*d*g),'minus':sig(x-.5*d*g)})
assert len(rows)+sum(ex.values())==len(source)
def score(sub):
 games=sorted({r['game'] for r in sub}); y=np.array([r['y'] for r in sub]); losses={}; metrics={}
 for k in ('p','ask','control','plus','minus'):
  p=np.array([r[k] for r in sub]); z=np.clip(p,.001,.999); l=np.column_stack(((p-y)**2,-y*np.log(z)-(1-y)*np.log1p(-z))); losses[k]=l; metrics[k]={'mean_p':float(p.mean()),'brier':float(l[:,0].mean()),'logloss':float(l[:,1].mean())}
 groups=[np.flatnonzero(np.array([r['game'] for r in sub])==game) for game in games]; rng=np.random.default_rng(337); draws=[np.concatenate([groups[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
 pairs={}
 for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  v=losses[a]-losses[b]; ci=np.quantile([v[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0) if draws else None
  pairs[a+'-'+b]={'brier':float(v[:,0].mean()),'logloss':float(v[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
 return {'n':len(sub),'games':len(games),'dates':len({r['date'] for r in sub}),'hits':int(y.sum()),'volume_positive':sum(r['volume_positive'] for r in sub),'bid_depletion_n':sum(r['bid_depletion']>0 for r in sub),'ask_depletion_n':sum(r['ask_depletion']>0 for r in sub),'nonzero_g':sum(r['g']!=0 for r in sub),'nonzero_interaction':sum(r['interaction']!=0 for r in sub),'g_range':[min(r['g'] for r in sub),max(r['g'] for r in sub)],'interaction_range':[min(r['interaction'] for r in sub),max(r['interaction'] for r in sub)],'metrics':metrics,'paired':pairs}
result={'prereg_commit':'9f748fff8','sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (R,Q,D/'PREREG.md')},'source_sides':len(source),'exclusions':dict(ex),'results':{k:score([r for r in rows if k=='all' or r['family']==k]) for k in ('all','spread','total') if any(k=='all' or r['family']==k for r in rows)}}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows)); (D/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n'); print(json.dumps(result,indent=2))

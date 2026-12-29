import collections,hashlib,json,math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_316')
R=Path('research/model_continuous/round_315/rows.jsonl')
Q=Path('research/model_continuous/round_313/quote_receipts.jsonl')
def read(p):
 with p.open() as f:return [json.loads(x) for x in f if x.strip()]
def valid(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def sig(x):return 1/(1+math.exp(-x))
src=read(R); rec=collections.defaultdict(list)
for q in read(Q):rec[q['ticker']].append(q)
assert len({r['ticker'] for r in src})==len(src)
rows=[];ex=collections.Counter()
for r in src:
 qs=rec[r['ticker']]
 if len(qs)!=1:ex['missing_or_duplicate_receipt']+=1;continue
 q=qs[0]['current'];b=q.get('yes_bid_size');a=q.get('yes_ask_size')
 if not (q['ticker']==r['ticker'] and str(q['game_id'])==r['game'] and q['family']==r['family'] and q['observed_at']==r['observed_at'] and q['start_utc']==r['start_utc'] and q['model_p']==r['p'] and q['yes_ask']==r['ask'] and q['side']=='yes' and q['market_status']=='active'):ex['receipt_mismatch']+=1;continue
 if not(valid(a) and valid(b) and a>=0 and b>=0 and a+b>0):ex['missing_invalid_size']+=1;continue
 players={tuple(x) for x in r['reported']};home=sum(x[0]=='home' for x in players);away=sum(x[0]=='away' for x in players)
 assert home+away==len(players)==r['n_reports'] and 0<r['p']<1 and r['y'] in (0,1)
 x=abs(home-away)/(1+home+away); z=(b-a)/(a+b);base=math.log(r['p']/(1-r['p']))+.05*x+.05*z
 rows.append({**{k:r[k] for k in ('ticker','game','date','family','p','ask','y','prior_at','observed_at','start_utc','settlement_ts')},'home_out':home,'away_out':away,'x':x,'bid_size':b,'ask_size':a,'z':z,'interaction':x*z,'control':sig(base),'plus':sig(base+.25*x*z),'minus':sig(base-.25*x*z)})
assert len(src)==len(rows)+sum(ex.values())
def score(rs):
 if not rs:return None
 y=np.array([r['y'] for r in rs]);g=np.array([r['game'] for r in rs]);games=sorted(set(g));loss={};metrics={}
 for k in ('p','ask','control','plus','minus'):
  p=np.array([r[k] for r in rs]);v=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(v)-(1-y)*np.log1p(-v)));metrics[k]={'mean':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
 groups=[np.flatnonzero(g==a) for a in games];rng=np.random.default_rng(316);draws=[np.concatenate([groups[i] for i in rng.integers(len(games),size=len(games))]) for _ in range(5000)] if len(games)>=10 else []
 paired={}
 for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
  paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
 return {'n':len(rs),'games':len(games),'dates':len({r['date'] for r in rs}),'hits':int(y.sum()),'nonzero_interaction':sum(r['interaction']!=0 for r in rs),'x_range':[min(r['x'] for r in rs),max(r['x'] for r in rs)],'z_range':[min(r['z'] for r in rs),max(r['z'] for r in rs)],'interaction_range':[min(r['interaction'] for r in rs),max(r['interaction'] for r in rs)],'metrics':metrics,'paired':paired}
res={'prereg_commit':'cdc72cb7c','source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (R,Q,D/'PREREG.md')},'source_sides':len(src),'exclusions':dict(ex),'results':{k:score([r for r in rows if k=='all' or r['family']==k]) for k in ('all','spread','total')}}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))

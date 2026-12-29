#!/usr/bin/env python3
import collections, datetime as dt, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
R=Path('/workspace/master-betting'); D=R/'research/model_continuous/round_197'
paths={'legs':R/'research/model_continuous/round_194/legs.jsonl','index':R/'data/real_kalshi_combos.jsonl','protocol':D/'PREREG.md'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def num(v):
 try:
  x=float(v); return x if math.isfinite(x) else None
 except (TypeError,ValueError):return None
legs=collections.defaultdict(list)
for line in paths['legs'].open():
 r=json.loads(line);legs[(r['ticket'],r['legs_file'])].append(r)
index=collections.defaultdict(set)
for line in paths['index'].open():
 try:r=json.loads(line)
 except json.JSONDecodeError:continue
 key=(r.get('market_ticker'),r.get('legs_file') or r.get('receipt'))
 if key not in legs:continue
 time=r.get('placed_at') or r.get('fill_time_utc') or r.get('ts_pt')
 try:day=dt.datetime.fromisoformat(time.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
 except (ValueError,TypeError,AttributeError):continue
 if day>'2026-11-30' or (day=='2026-11-29' and 'live' in (str(key[1])+str(r.get('source',''))).lower()):continue
 if not(num(r.get('contracts')) and num(r.get('contracts'))>0 and (r.get('order_id') or r.get('source')=='kalshi_api_fill')):continue
 index[key].add((day,str(r.get('side','')).lower(),num(r.get('contracts')),num(r.get('cost')),num(r.get('max_payout'))))
output=[]
for key,ls in sorted(legs.items()):
 row={'ticket':key[0],'legs_file':key[1],'n_legs':len(ls)};matches=index.get(key,set())
 if len(matches)!=1:row['status']='index_missing' if not matches else 'index_conflict'
 elif any(x.get('status')!='graded' for x in ls):row['status']='incomplete_or_excluded_legs'
 elif len({(x['ticker'],x['side']) for x in ls})!=len(ls):row['status']='duplicate_leg'
 else:
  day,side,contracts,cost,payout=next(iter(matches))
  if side!='yes':row['status']='combo_not_explicit_yes'
  elif cost is None or payout is None or not(0<cost<payout) or abs(contracts-payout)>.01:row['status']='invalid_cost_payout'
  else:
   assert all(x['hit'] in (0,1) and x['side'] in ('yes','no') for x in ls)
   row.update(status='included',date=day,price=cost/payout,cost=cost,payout=payout,contracts=contracts,hit=int(all(x['hit']==1 for x in ls)))
 output.append(row)
valid=[r for r in output if r['status']=='included']
def stats(rows):
 if not rows:return {'n':0,'hits':0}
 p=np.array([x['price'] for x in rows]);y=np.array([x['hit'] for x in rows]);q=np.clip(p,.001,.999)
 return {'n':len(rows),'hits':int(y.sum()),'dates':len({x['date'] for x in rows}),'mean_price':float(p.mean()),'hit_rate':float(y.mean()),'hit_minus_price':float((y-p).mean()),'brier':float(((p-y)**2).mean()),'logloss':float((-y*np.log(q)-(1-y)*np.log1p(-q)).mean())}
buckets={'fewer_than_2':lambda n:n<2,'2_4':lambda n:2<=n<=4,'5_9':lambda n:5<=n<=9,'10_19':lambda n:10<=n<=19,'20_39':lambda n:20<=n<=39,'40_plus':lambda n:n>=40}
res={'sha256':{k:sha(v) for k,v in paths.items()},'statuses':dict(collections.Counter(r['status'] for r in output)),'overall':stats(valid),'buckets':{k:stats([r for r in valid if f(r['n_legs'])]) for k,f in buckets.items()}}
dates=sorted({r['date'] for r in valid})
if len(dates)>=10:
 groups=[[r['hit']-r['price'] for r in valid if r['date']==d] for d in dates];rng=np.random.default_rng(197);draw=[]
 for _ in range(10000):
  ix=rng.integers(0,len(dates),len(dates)); a=[x for i in ix for x in groups[i]];draw.append(sum(a)/len(a))
 res['date_bootstrap_hit_minus_price_95']=np.quantile(draw,[.025,.975]).tolist()
(D/'tickets.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))

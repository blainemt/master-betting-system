#!/usr/bin/env python3
import collections, datetime as dt, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
R=Path('/workspace/master-betting');D=R/'research/model_continuous/round_197'
paths={'legs':R/'research/model_continuous/round_194/legs.jsonl','index':R/'data/real_kalshi_combos.jsonl','protocol':D/'PREREG.md'}
results=json.loads((D/'results.json').read_text());out=json.loads((D/'tickets.json').read_text())
for k,p in paths.items():assert hashlib.sha256(p.read_bytes()).hexdigest()==results['sha256'][k]
groups=collections.defaultdict(list)
for line in paths['legs'].open():
 x=json.loads(line);groups[(x['ticket'],x['legs_file'])].append(x)
assert len(out)==len(groups)==len({(x['ticket'],x['legs_file']) for x in out})
assert dict(collections.Counter(x['status'] for x in out))==results['statuses']
# Reconstruct candidate index evidence independently, retaining only fields specified in the protocol.
lookup=collections.defaultdict(set)
def number(x):
 try:v=float(x);return v if math.isfinite(v) else None
 except (TypeError,ValueError):return None
for line in paths['index'].open():
 try:r=json.loads(line)
 except ValueError:continue
 key=(r.get('market_ticker'),r.get('legs_file') or r.get('receipt'))
 if key not in groups:continue
 try:day=dt.datetime.fromisoformat((r.get('placed_at') or r.get('fill_time_utc') or r.get('ts_pt')).replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
 except (ValueError,TypeError,AttributeError):continue
 con=number(r.get('contracts'))
 if day>'2026-11-30' or (day=='2026-11-29' and 'live' in (str(key[1])+str(r.get('source',''))).lower()) or not con or con<=0 or not(r.get('order_id') or r.get('source')=='kalshi_api_fill'):continue
 lookup[key].add((day,str(r.get('side','')).lower(),con,number(r.get('cost')),number(r.get('max_payout'))))
for row in out:
 key=(row['ticket'],row['legs_file']); ls=groups[key];matches=lookup[key];assert row['n_legs']==len(ls)
 if not matches:reason='index_missing'
 elif len(matches)>1:reason='index_conflict'
 elif any(l.get('status')!='graded' for l in ls):reason='incomplete_or_excluded_legs'
 elif len({(l['ticker'],l['side']) for l in ls})!=len(ls):reason='duplicate_leg'
 else:
  day,side,c,cost,payout=next(iter(matches))
  if side!='yes':reason='combo_not_explicit_yes'
  elif cost is None or payout is None or not (0<cost<payout) or abs(c-payout)>.01:reason='invalid_cost_payout'
  else:
   reason='included';assert row['date']==day and row['price']==cost/payout and row['hit']==int(all(l['hit']==1 for l in ls))
   assert all(l['hit']==int(l['side']==l['market_result']) and '26NOV29' not in l['ticker'] for l in ls)
 assert row['status']==reason
valid=[x for x in out if x['status']=='included'];overall=results['overall'];assert overall['n']==len(valid);assert overall['hits']==sum(x['hit'] for x in valid);assert overall['dates']==len({x['date'] for x in valid})
if valid:
 n=len(valid); p=sum(x['price'] for x in valid)/n; h=sum(x['hit'] for x in valid)/n
 assert abs(overall['mean_price']-p)<1e-12 and abs(overall['hit_rate']-h)<1e-12 and abs(overall['hit_minus_price']-(h-p))<1e-12
 assert abs(overall['brier']-sum((x['price']-x['hit'])**2 for x in valid)/n)<1e-12
 assert abs(overall['logloss']-sum(-x['hit']*math.log(min(.999,max(.001,x['price'])))-(1-x['hit'])*math.log1p(-min(.999,max(.001,x['price']))) for x in valid)/n)<1e-12
assert sum(x['n'] for x in results['buckets'].values())==len(valid)
assert sum(x['hits'] for x in results['buckets'].values())==overall['hits']
assert len({x['date'] for x in valid})<10 and 'date_bootstrap_hit_minus_price_95' not in results
print(json.dumps({'verified_tickets':len(out),'included':len(valid),'included_legs':sum(x['n_legs'] for x in valid),'included_missed_legs':sum(1-l['hit'] for x in valid for l in groups[(x['ticket'],x['legs_file'])]),'checks':'pass'},indent=2))

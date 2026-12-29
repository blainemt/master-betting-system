#!/usr/bin/env python3
"""Independent arithmetic check of fixed selected sides and daily allocations."""
import collections, decimal, hashlib, json, math, statistics
from pathlib import Path
root=Path('research/model_continuous/round_195')
src=Path('research/model_continuous/round_194/legs.jsonl')
out=json.loads((root/'results.json').read_text())
assert hashlib.sha256(src.read_bytes()).hexdigest()==out['source_sha256']
assert hashlib.sha256((root/'PREREG.md').read_bytes()).hexdigest()==out['prereg_sha256']
raw=[json.loads(x) for x in src.open()]
pairs=[x for x in raw if x['status']=='graded' and x.get('p') is not None and x.get('ask') is not None]
bykey=collections.defaultdict(list)
for x in pairs: bykey[(x['ticket_date_pt'],x['ticker'],x['side'])].append(x)
rows=[min(v,key=lambda r:(r['ticket'],r['leg_index'])) for v in bykey.values()]
assert len(pairs)==out['paired_occurrences'] and len(rows)==out['paired_distinct_date_ticker_side']
sel=[]
for x in rows:
 p=x['p']; a=x['ask']
 if x.get('game') and 0<a<1 and 0<=p<.95:
  q=decimal.Decimal(str(a)); fee=(decimal.Decimal('7')*q*(1-q)).to_integral_value(rounding=decimal.ROUND_CEILING)/100
  c=float(q+fee)
  if c<1 and p>c: sel.append((x,c))
assert len(sel)==out['selected_n'] and sum(x['hit'] for x,c in sel)==out['selected_hits']
assert len({x['game'] for x,c in sel})==out['selected_games']
assert dict(collections.Counter(x['sport'] for x,c in sel))==out['sports']
assert abs(statistics.mean(x['p'] for x,c in sel)-out['mean_p'])<1e-12
assert abs(statistics.mean(x['ask'] for x,c in sel)-out['mean_ask'])<1e-12
b=statistics.mean((x['p']-x['hit'])**2-(x['ask']-x['hit'])**2 for x,c in sel)
assert abs(b-out['model_minus_ask_brier'])<1e-12
def logloss(p,y):
 p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log(1-p)
l=statistics.mean(logloss(x['p'],x['hit'])-logloss(x['ask'],x['hit']) for x,c in sel)
assert abs(l-out['model_minus_ask_logloss'])<1e-12
for d in out['daily']:
 group=[(x,c) for x,c in sel if x['ticket_date_pt']==d['date']]
 assert len(group)==d['n'] and len({x['game'] for x,c in group})==d['games'] and sum(x['hit'] for x,c in group)==d['hits']
 # Direct weighted averages of individual fractional returns.
 ws={'brier_gradient':[(x['p']-x['ask'])*c for x,c in group], 'kelly_like':[(x['p']-c)/(1-c) for x,c in group], 'equal_dollar':[1 for x,c in group]}
 for name,w in ws.items():
  total=sum(w); actual=sum(weight*(x['hit']-c)/c for (x,c),weight in zip(group,w))/total
  assert abs(actual-d[name])<1e-12
for name in ('brier_gradient','kelly_like','equal_dollar'):
 assert abs(statistics.mean(d[name] for d in out['daily'])-out[name+'_mean_return'])<1e-12
print('PASS: fingerprints, deduplication, selection, fee rounding, scores and each daily allocation')

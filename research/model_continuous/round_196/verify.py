#!/usr/bin/env python3
"""Independently check saved allocations, source linkage and scalar arithmetic."""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import hashlib,json,math
import numpy as np
root=Path('research/model_continuous/round_196')
res=json.loads((root/'results.json').read_text()); alloc=json.loads((root/'allocations.json').read_text()); src=Path('research/model_continuous/round_194/legs.jsonl'); prior=json.loads(Path('research/model_continuous/round_195/results.json').read_text())
assert hashlib.sha256(src.read_bytes()).hexdigest()==res['source_sha256']
assert hashlib.sha256((root/'PREREG.md').read_bytes()).hexdigest()==res['prereg_sha256']
rows=sorted((r for r in map(json.loads,src.open()) if r['status']=='graded' and r.get('p') is not None and r.get('ask') is not None),key=lambda r:(r['ticket'],r['leg_index']))
u={}
for r in rows: u.setdefault((r['ticket_date_pt'],r['ticker'],r['side']),r)
expected={}
for k,r in u.items():
 p=float(r['p']); a=float(r['ask'])
 if not(r.get('game') and 0<a<1 and 0<=p<.95): continue
 x=Decimal(str(r['ask'])); c=a+float((Decimal('7')*x*(1-x)).to_integral_value(rounding=ROUND_CEILING)/100)
 if c<1 and p>c: expected[k]=(r,c)
assert len(rows)==res['paired_occurrences']==1624 and len(u)==res['paired_unique']==978
assert len(expected)==len(alloc)==res['selected_n']==386 and len({r['game'] for r in alloc})==res['selected_games']==89
assert len({r['date'] for r in alloc})==res['selected_dates']==9 and sum(r['hit'] for r in alloc)==res['selected_hits']==330
G=defaultdict(list)
for r in alloc:
 k=(r['date'],r['ticker'],r['side']); original,c=expected.pop(k)
 assert r['game']==original['game'] and r['hit']==original['hit'] and abs(r['cost']-c)<1e-12 and r['p']==original['p'] and r['ask']==original['ask']
 G[r['date']].append(r)
assert not expected
for d in res['daily']:
 rr=G[d['date']]; assert len(rr)==d['n'] and sum(r['hit'] for r in rr)==d['hits'] and len({r['game'] for r in rr})==d['games']
 for name,key in [('base','base_weight'),('candidate','candidate_weight')]:
  assert abs(sum(r[key] for r in rr)-1)<1e-8 and min(r[key] for r in rr)>-1e-8
  ret=sum(r[key]*(r['hit']/r['cost']-1) for r in rr)
  mx=max(sum(r[key] for r in rr if r['game']==g) for g in {r['game'] for r in rr})
  miss=sum(r[key]*(1-r['p'])/r['cost'] for r in rr)
  sq=sum(a[key]*b[key]/a['cost']/b['cost']*((1-max(a['p'],b['p'])) if a['game']==b['game'] else (1-a['p'])*(1-b['p'])) for a in rr for b in rr)
  obj=-sum(r[key]*(r['p']-r['cost'])/r['cost'] for r in rr)+.2*sq
  for actual,field in [(ret,'return'),(mx,'max_game_share'),(miss,'scenario_miss_exposure'),(sq,'scenario_squared_miss'),(obj,'objective')]: assert abs(actual-d[name][field])<1e-8
 assert d['candidate']['objective']<=d['base']['objective']+1e-7
 bden=sum((r['p']-r['ask'])*r['cost'] for r in rr)
 for r in rr: assert abs(r['base_weight']-(r['p']-r['ask'])*r['cost']/bden)<1e-10
for d,old in zip(res['daily'],prior['daily']): assert d['date']==old['date'] and abs(d['base']['return']-old['brier_gradient'])<1e-10
avg=lambda v:sum(v)/len(v)
assert abs(avg([d['candidate']['return'] for d in res['daily']])-res['mean_candidate_return'])<1e-10
assert abs(avg([d['base']['return'] for d in res['daily']])-res['mean_base_return'])<1e-10
v=np.array([d['candidate']['return']-d['base']['return'] for d in res['daily']]); rng=np.random.default_rng(196); idx=rng.integers(0,len(v),size=(5000,len(v))); assert np.allclose(np.quantile(v[idx].mean(axis=1),[.025,.975]),res['date_bootstrap_95'])
assert abs(avg([(r['p']-r['hit'])**2-(r['ask']-r['hit'])**2 for r in alloc])-res['brier_model_minus_ask'])<1e-10
ll=lambda p,y:-y*math.log(max(.001,min(.999,p)))-(1-y)*math.log(1-max(.001,min(.999,p)))
assert abs(avg([ll(r['p'],r['hit'])-ll(r['ask'],r['hit']) for r in alloc])-res['logloss_model_minus_ask'])<1e-10
print('PASS: source hashes, 978 paired rows, 386 selections, all 9 allocations, objective, baseline and bootstrap')

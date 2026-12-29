#!/usr/bin/env python3
"""Paired score differences, date- and event-day-clustered; restricted test only."""
import collections, importlib.util, json, math, random
from pathlib import Path
spec=importlib.util.spec_from_file_location('r243', 'research/model_continuous/round_243/refit.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
rows, hashes, _=m.load('2026-11-21','2026-11-27')
base=Path('research/model_researcher/round_243')
r=json.loads((base/'results.json').read_text())
assert hashes==r['test_hashes'] and len(rows)==r['test']['n']
def loss(p,y):
 p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
def calc(rs,key):
 grouped=collections.defaultdict(list)
 for x in rs:
  y=x['y']; grouped[x[key]].append(((x['p']-y)**2-(x['ask']-y)**2,loss(x['p'],y)-loss(x['ask'],y)))
 values=[(len(v),math.fsum(x[0] for x in v),math.fsum(x[1] for x in v)) for v in grouped.values()]
 rng=random.Random(243); out=[[],[]]
 for _ in range(2000):
  ss=[values[rng.randrange(len(values))] for _ in values]; n=sum(v[0] for v in ss)
  for k in (0,1):out[k].append(sum(v[k+1] for v in ss)/n)
 for x in out:x.sort()
 return {'clusters':len(values),'brier':[out[0][50],out[0][1949]],'logloss':[out[1][50],out[1][1949]]}
result={}
for cell in ('nba|prop','nhl|prop'):
 rs=[x for x in rows if x['cell']==cell]; rcell=r['test_by_cell'][cell]
 result[cell]={'n':len(rs),'model_minus_ask_brier':rcell['brier']['p']-rcell['brier']['ask'],'model_minus_ask_logloss':rcell['logloss']['p']-rcell['logloss']['ask'],'day':calc(rs,'day'),'game':calc(rs,'game')}
(base/'score_intervals.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2))

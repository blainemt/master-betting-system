#!/usr/bin/env python3
"""Independently recheck saved-row arithmetic and describe each prop market."""
import collections,csv,gzip,json,math
from pathlib import Path
import numpy as np
import study
H=Path(__file__).resolve().parent
rows=[]
with gzip.open(H/'slice.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  for k in ('a','b','p','f','w'):r[k]=float(r[k])
  r['y']=int(r['y']);rows.append(r)
result=json.loads((H/'results.json').read_text());checks={}
for name,sel in [('discovery',lambda r:r['day']<='2026-11-19'),('validation',lambda r:r['day']>='2026-11-20')]:
 rr=[r for r in rows if sel(r)];o=result[name]
 checks[name+'_n']=len(rr)==o['n'];checks[name+'_formula']=all(abs(r['f']-((r['a']+1-r['b'])/2+(.25 if r['w']>=.04 else .75)*(r['p']-(r['a']+1-r['b'])/2)))<1e-12 for r in rr)
 for key,field in [('a','ll_ask'),('p','ll_model'),('f','ll_forecast')]:
  val=sum(-math.log(r[key] if r['y'] else 1-r[key]) for r in rr)/len(rr) if rr else None
  checks[name+'_'+field]=(val is None and o.get(field) is None) or abs(val-o[field])<1e-12
 # Separate YES and NO selected-position economics; same frozen selection as study.
 for side in ('yes','no'):
  chosen=[]
  for r in rr:
   ey=r['f']-r['a']-.07*r['a']*(1-r['a']);en=1-r['f']-r['b']-.07*r['b']*(1-r['b'])
   if max(ey,en)>0 and ((ey>=en)==(side=='yes')):chosen.append(r)
  o.setdefault('by_side_check',{})[side]=study.econ(chosen)
 groups=collections.defaultdict(list)
 for r in rr:groups[r['market']].append(r)
 def describe(v):
  n=len(v); y=sum(r['y'] for r in v)
  ll=lambda k:sum(-math.log(r[k] if r['y'] else 1-r[k]) for r in v)/n
  return {'n':n,'games':len({r['game'] for r in v}),'hits':y,'hit_rate':y/n,'mean_ask':sum(r['a'] for r in v)/n,'mean_model':sum(r['p'] for r in v)/n,'mean_forecast':sum(r['f'] for r in v)/n,'ll_ask':ll('a'),'ll_model':ll('p'),'ll_forecast':ll('f'),'selected_economics':study.econ(v)}
 o['by_market']={k:describe(v) for k,v in sorted(groups.items())}
checks['all_rows_exposed_nov_6_28']=all('2026-11-06'<=r['day']<='2026-11-28' for r in rows)
checks['unique_day_ticker']=len({(r['day'],r['ticker']) for r in rows})==len(rows)
checks['source_row_count']=len(rows)==result['rows']
with (H/'verification.json').open('x') as f:json.dump({'checks':checks,'all_pass':all(checks.values()),'note':'Arithmetic validation of saved slice only, not source clock, event identity, independent settlement or executable depth.'},f,indent=2,sort_keys=True);f.write('\n')
with (H/'breakdown.json').open('x') as f:json.dump({x:{'by_market':result[x]['by_market'],'by_side':result[x]['by_side_check']} for x in ('discovery','validation')},f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
print(json.dumps({'checks':checks,'market_counts':{x:{k:v['n'] for k,v in result[x]['by_market'].items()} for x in ('discovery','validation')},'by_side':{x:result[x]['by_side_check'] for x in ('discovery','validation')}},indent=2))

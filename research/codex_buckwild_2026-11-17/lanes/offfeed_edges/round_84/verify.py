#!/usr/bin/env python3
"""Independent aggregate recomputation of 2025–26 point estimates only."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import json, math, collections, csv, gzip
P=Path(__file__).resolve().parent
src=P.parent/'round_4/nhl_2021_2025_slice.csv.gz'
groups=collections.defaultdict(list)
with gzip.open(src,'rt',newline='') as f:
 for r in csv.DictReader(f):
  assert 2021<=int(r['season'])<=2025
  if r['neutral_site_verified']!='0' or not all(r[k] for k in ('gid','team','arena','venue','game_date','sog','missed')):continue
  s=float(r['sog']); m=float(r['missed'])
  if s<0 or m<0 or s+m<=0:continue
  groups[r['gid']].append(r)
valid=[]
for g in groups.values():
 if len(g)!=2 or sorted(r['side'] for r in g)!=['away','home']:continue
 if any(len({r[k] for r in g})!=v for k,v in [('arena',1),('venue',1),('season',1),('game_date',1),('team',2)]):continue
 valid.append(next(r for r in g if r['side']=='away'))
train=[r for r in valid if int(r['season'])<2025]; recent=[r for r in train if int(r['season'])==2024];ev=[r for r in valid if int(r['season'])==2025]
def sums(rows):return sum(float(r['sog']) for r in rows),sum(float(r['sog'])+float(r['missed']) for r in rows)
a,b=sums(train);c,d=sums(recent);league=a/b;delta=c/d-league
teams=collections.defaultdict(list)
for r in train:teams[r['team']].append(r)
base={}
for t,rs in teams.items():
 if len(rs)>=10:
  a,b=sums(rs);base[t]=(a+100*league)/(b+100)
vals=collections.defaultdict(float);count=0
for r in ev:
 if r['team'] not in base:continue
 count+=1;y=float(r['sog']);miss=float(r['missed']);p=base[r['team']];q=max(.005,min(.995,p+delta));n=y+miss
 vals['attempts']+=n; vals['observed']+=y;vals['baseline']+=n*p;vals['challenger']+=n*q
 vals['ll_base']+=-y*math.log(p)-miss*math.log1p(-p);vals['ll_adj']+=-y*math.log(q)-miss*math.log1p(-q)
n=vals['attempts'];actual={'games':count,'attempts':int(n),'delta':delta,'observed':vals['observed']/n,'baseline_mean':vals['baseline']/n,'adjusted_mean':vals['challenger']/n,'baseline_ll':vals['ll_base']/n,'adjusted_ll':vals['ll_adj']/n}
expected=next(r for r in json.loads((P/'results.json').read_text())['results'] if r['season']==2025 and r['direction']=='persistence')
diffs={k:float(actual[k]-expected[k]) for k in actual};assert all(abs(v)<1e-10 for v in diffs.values())
out={'passed':True,'scope':'2025–26 point estimates and counts from same source, not source validity, intervals or p values','differences':diffs}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))

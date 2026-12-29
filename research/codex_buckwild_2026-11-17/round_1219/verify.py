#!/usr/bin/env python3
"""Independent reconstruction of high-tail cap fits and core paper scores."""
import gzip, json, math
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
res=json.loads((OUT/'results.json').read_text())
base=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
rows=[]
for day in range(6,28):
 date=f'2026-11-{day:02d}'; files=list((base/date).glob('leg_grades*.json.gz'))
 if not files: continue
 assert len(files)==1
 with gzip.open(files[0],'rt') as f: src=json.load(f)
 seen=set()
 for r in src:
  key=(r.get('ticker'),r.get('side')); assert key not in seen; seen.add(key)
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p=float(r['model_p']); ask=float(r['ask'])
  except (KeyError,ValueError,TypeError): continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(ask) and 0<ask<1 and p>.9): continue
  rows.append((date,date+':'+str(r['ticker']).split('-')[1],p,ask,int(r['grade']=='win')))
all_test=[]
for day in range(19,28):
 date=f'2026-11-{day:02d}'; train=[r for r in rows if r[0]<date]; test=[r for r in rows if r[0]==date]; counts=Counter(r[1] for r in train)
 # All reported fitted caps are below every raw high-tail p, so the optimum is the
 # weighted hit rate rounded to the best grid point; check directly on adjacent grid points.
 for label,weights in [('game_cap',[1/counts[r[1]] for r in train]),('side_cap',[1]*len(train))]:
  rate=sum(w*r[4] for w,r in zip(weights,train))/sum(weights)
  candidates=[i/1000 for i in range(500,951)]
  def nll(c): return -sum(w*(r[4]*math.log(c)+(1-r[4])*math.log(1-c)) for w,r in zip(weights,train))
  assert rate<.9
  predicted=min(candidates,key=lambda c:(nll(c),-c))
  assert abs(predicted-res['caps'][date][label])<1e-12,(date,label,predicted,res['caps'][date][label])
 c=res['caps'][date]['game_cap']
 all_test.extend((r,c) for r in test)
r=res['bands']['high']; n=len(all_test); wins=sum(row[4] for row,c in all_test)
assert n==r['n'] and wins==r['wins']
def ll(p,y):
 p=max(1e-6,min(1-1e-6,p)); return -(y*math.log(p)+(1-y)*math.log1p(-p))
for name,selector in [('raw',lambda row,c:row[2]),('ask',lambda row,c:row[3]),('game_cap',lambda row,c:c)]:
 preds=[selector(row,c) for row,c in all_test]
 L=sum(ll(p,row[4]) for (row,c),p in zip(all_test,preds))/n
 B=sum((p-row[4])**2 for (row,c),p in zip(all_test,preds))/n
 assert abs(L-r[name]['logloss'])<1e-10 and abs(B-r[name]['brier'])<1e-10
cost=sum(row[3]+math.ceil(100*.07*row[3]*(1-row[3])-1e-12)/100 for row,c in all_test)
assert abs(cost-r['paper']['cost'])<1e-8 and abs(wins-cost-r['paper']['net'])<1e-8
assert sum(v['n'] for v in res['by_sport'].values())==n
assert sum(v['wins'] for v in res['by_market'].values())==wins
print(f'PASS: {n} exposed sides, {wins} wins; all 18 daily caps, core losses and fixed-price costs reconciled')

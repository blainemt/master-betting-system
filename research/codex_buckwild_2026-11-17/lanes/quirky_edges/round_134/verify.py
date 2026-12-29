#!/usr/bin/env python3
"""Check saved summaries without opening source data or sealed rows."""
import json, math
from pathlib import Path
p=Path(__file__).with_name('results.json'); r=json.loads(p.read_text()); ts=r['tests']
assert len(ts)==5 and r['counts']['validation']==2301
assert sum(r['seasons'][str(y)]['baseline']['n'] for y in (2024,2025))==r['counts']['validation']
ps=[t['p_two_sided'] for t in ts]+[1]*5
order=sorted(range(10),key=ps.__getitem__); bh=[1.]*10; current=1.
for j in range(9,-1,-1):
 i=order[j];current=min(current,ps[i]*10/(j+1));bh[i]=current
for i,t in enumerate(ts):
 assert abs(t['q_bh']-bh[i])<1e-12
 assert abs(t['q_by']-min(1.,bh[i]*sum(1/k for k in range(1,11))))<1e-12
 weighted=sum(t['seasons'][str(y)]['gain']*t['seasons'][str(y)]['metrics']['n'] for y in (2024,2025))/r['counts']['validation']
 assert abs(weighted-t['pooled_gain'])<1e-12
 assert not t['developmental_lead']
print(json.dumps({'verified':'five tests, ten-slot BH/BY and weighted pooled gains; no developmental lead','limits':'does not independently reconstruct feature rows, source provenance, model fit, CIs or economics'}))

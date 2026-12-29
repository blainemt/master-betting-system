#!/usr/bin/env python3
"""Independent accounting checks; does not replay row construction."""
import json,math
from pathlib import Path
p=Path(__file__).with_name('results.json');r=json.loads(p.read_text());tests=r['tests'];ps=[t['p_two_sided'] for t in tests]+[1]*5
# Direct definition: q_i = min_{j >= rank_i}(m p_(j)/j), capped at one.
s=sorted(enumerate(ps),key=lambda x:x[1]); n=len(s); expected={}
for rank,(idx,pv) in enumerate(s,1):expected[idx]=min([1.]+[n*s[j-1][1]/j for j in range(rank,n+1)])
for i,t in enumerate(tests):
 assert abs(t['q_bh']-expected[i])<1e-12
 assert abs(t['q_by']-min(1,expected[i]*sum(1/j for j in range(1,n+1))))<1e-12
 n1=t['seasons']['2024']['metrics']['n'];n2=t['seasons']['2025']['metrics']['n']
 weighted=(n1*t['seasons']['2024']['gain']+n2*t['seasons']['2025']['gain'])/(n1+n2)
 assert abs(weighted-t['pooled_gain'])<1e-12
 assert abs((r['seasons']['pooled']['baseline']['log_loss']-t['pooled_gain'])-(n1*t['seasons']['2024']['metrics']['log_loss']+n2*t['seasons']['2025']['metrics']['log_loss'])/(n1+n2))<1e-12
 assert t['developmental_lead'] is False
assert sum(r['counts']['train_by_season'].values())==r['counts']['train']
print(json.dumps({'status':'passed','checks':['independent BH/BY definition for ten slots','season-weighted gains and losses','training count accounting','frozen gate'], 'limitations':'Does not independently reconstruct histories, source timestamps, prices, or settlement.'},indent=2))

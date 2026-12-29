#!/usr/bin/env python3
"""Apply the preregistered joint 14-slot correction, without changing either input."""
from pathlib import Path
import json
import numpy as np
p=Path(__file__).resolve().parent
x=json.loads((p/'predictive.json').read_text()); e=json.loads((p/'economic.json').read_text())
keys=x['multiplicity']['keys'];assert len(keys)==6
names=keys+['economic_higher_model','economic_opposite']+[f'feature_economic_{i}' for i in range(6)]
vals=[x['tests'][k]['pooled']['p'] for k in keys]+[e['sides'][s]['p_two_sided'] or 1 for s in ('higher_model','opposite')]+[1.]*6
assert len(vals)==14
pvals=np.array(vals);order=np.argsort(pvals);n=len(pvals)
def adj(mult):
 q=np.empty(n);q[order]=np.minimum(1,np.minimum.accumulate((pvals[order]*n*mult/np.arange(1,n+1))[::-1])[::-1]);return q
bh=adj(1);by=adj(sum(1/j for j in range(1,n+1)))
results=[]
for i,name in enumerate(names):
 item={'name':name,'p':float(pvals[i]),'BH':float(bh[i]),'BY':float(by[i])}
 if i<6:
  t=x['tests'][name];v=t['pooled'];item['development_pass']=bool(t['2024-25']['gain']>0 and t['2025-26']['gain']>0 and v['game_ci'][0]>0 and v['date_ci'][0]>0 and by[i]<.05 and v['eligible'])
 results.append(item)
out={'slots':n,'note':'Both earlier individual-script correction blocks are superseded by this joint 14-slot table. Unavailable feature economics have p=1.','tests':results}
(p/'multiplicity.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2))

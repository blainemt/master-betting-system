#!/usr/bin/env python3
"""Reconcile reported aggregates independently of the study's aggregation code."""
import json, math, subprocess
from pathlib import Path
h=Path(__file__).resolve().parent
root=h.parents[4]
r=json.loads((h/'results.json').read_text())
checks={}
def check(name, test): checks[name]=bool(test)
rel=(h/'PREREG.md').relative_to(root).as_posix()
check('committed_prereg_bytes',subprocess.check_output(['git','show',f"{r['prereg_commit']}:{rel}"],cwd=root)==(h/'PREREG.md').read_bytes())
a,b=r['seasons']['2025'],r['seasons']['2026']; p=r['pooled']; n=a['n']+b['n']
check('n_and_wins',n==p['n'] and a['wins']+b['wins']==p['wins'])
check('train_n',r['train_n']==r['funnel']['survivors']['2022']+r['funnel']['survivors']['2023']+r['funnel']['survivors']['2024'])
for k in ('hit_rate','gain','mean_abs_revision'):
 check('weighted_'+k,math.isclose(p[k],(a['n']*a[k]+b['n']*b[k])/n,abs_tol=1e-12))
for k in ('ll','brier','mean_prob'):
 for j in (0,1):
  check(f'weighted_{k}_{j}',math.isclose(p[k][j],(a['n']*a[k][j]+b['n']*b[k][j])/n,abs_tol=1e-12))
for z,name in ((a,'2025'),(b,'2026'),(p,'pooled')):
 check('gain_'+name,math.isclose(z['gain'],z['ll'][0]-z['ll'][1],abs_tol=1e-12))
 check('hit_'+name,math.isclose(z['hit_rate'],z['wins']/z['n'],abs_tol=1e-12))
ps=[a['p_two_sided'],b['p_two_sided'],p['p_two_sided'],1.,1.]
def adjust(v,by):
 m=len(v); order=sorted(range(m),key=v.__getitem__); out=[1.]*m; running=1.; factor=sum(1/i for i in range(1,m+1)) if by else 1.
 for rank in range(m,0,-1):
  idx=order[rank-1]; running=min(running,v[idx]*m*factor/rank);out[idx]=running
 return out
for name,by in [('bh_q',False),('by_q',True)]:
 check(name,all(math.isclose(x,y,abs_tol=1e-12) for x,y in zip(r[name],adjust(ps,by))))
check('test_counts',r['tests_planned']==5 and r['predictive_tests_run']==3 and r['economic_tests_run']==0)
check('historical_only',set(r['funnel']['survivors'])==set(map(str,range(2022,2027))))
result={'checks_passed':sum(checks.values()),'checks_total':len(checks),'all_passed':all(checks.values()),'checks':checks,'limitations':'Arithmetic and prereg byte reconciliation only; no independent source, simulation, clock, pricing, execution, or finality verification.'}
(h/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
if not result['all_passed']: raise SystemExit(1)

#!/usr/bin/env python3
"""Independent arithmetic checks; does not regenerate simulation draws."""
import json, math, subprocess
from pathlib import Path
from scipy.stats import binomtest, norm
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text()); rows=r['cells']; n=r['datasets_per_cell']; checks=[]
def check(label,condition):
 checks.append({'check':label,'pass':bool(condition)})
assert subprocess.check_output(['git','show',r['prereg']+':research/codex_buckwild_2026-11-17/lanes/playbook_claims/round_129/PREREG.md'])==(p/'PREREG.md').read_bytes()
ps=[binomtest(x['misses'],n,.05).pvalue for x in rows]
for i,x in enumerate(rows):
 d=x['days']; shift={'null':(0,0),'wide':(0,.04),'narrow':(.04,0)}[x['scenario']]
 # Bernoulli expected squared error derived independently as q*q + p*(1-2*q).
 grid=[.3,.4,.5]
 expected=sum((b-a)*(1-2*q) for q in grid for a,b in [shift])/3
 check(f'{i} truth',math.isclose(x['truth'],expected,abs_tol=1e-14))
 check(f'{i} counts',x['games']==2*d and x['players_narrow']==6*d and x['players_wide']==12*d and x['observations']==54*d)
 check(f'{i} p',math.isclose(x['p'],ps[i],abs_tol=1e-14))
 for label,k in [('miss_wilson',x['misses']),('correct_wilson',x['correct_zero_exclusions'])]:
  z=norm.ppf(.975); f=k/n; den=1+z*z/n; center=(f+z*z/(2*n))/den; half=z*math.sqrt(f*(1-f)/n+z*z/(4*n*n))/den
  check(f'{i} {label}',all(abs(a-b)<1e-12 for a,b in zip(x[label],(center-half,center+half))))
order=sorted(range(6),key=lambda i:ps[i]);H=sum(1/j for j in range(1,7))
for factor,key in [(1,'bh'),(H,'by')]:
 # Direct adjusted p definition: min over all larger ranks.
 for rank,j in enumerate(order,1):
  q=min([1.]+[ps[order[k-1]]*6*factor/k for k in range(rank,7)])
  check(f'{j} {key}',abs(rows[j][key]-q)<1e-12)
check('no invalid',all(x['invalid']==0 for x in rows))
check('method verdict',r['method_screen_pass']==all(x['by']>.1 and .90<=1-x['misses']/n<=.99 for x in rows))
check('power verdict',r['practical_detection_pass']==all(x['correct_zero_exclusions']/n>=.8 for x in rows if x['days']==192 and x['scenario']!='null'))
report={'checks':len(checks),'all_pass':all(x['pass'] for x in checks),'details':checks,'limits':'Arithmetic only; simulation and RNG were not independently rerun.'}
(p/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'checks':len(checks),'all_pass':report['all_pass']}))
assert report['all_pass']

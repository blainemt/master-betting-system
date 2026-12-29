#!/usr/bin/env python3
import importlib.util, json, math, subprocess
from pathlib import Path
from scipy.stats import binomtest, norm
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text()); rows=r['results']; assert r['family_m']==len(rows)==3
for row in rows:
    k=row['noncoverage']; n=r['datasets_per_scenario']
    assert k==row['miss_below']+row['miss_above']+row['invalid']
    assert math.isclose(binomtest(k,n,.05).pvalue,row['p_value'],rel_tol=1e-12)
    z=norm.ppf(.975); ph=k/n; den=1+z*z/n
    ci=((ph+z*z/(2*n))/den-z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/den,(ph+z*z/(2*n))/den+z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/den)
    assert all(math.isclose(a,b,abs_tol=1e-12) for a,b in zip(ci,row['noncoverage_wilson']))
    assert math.isclose(row['bias'],row['mean_estimate']-row['truth'],abs_tol=1e-14)
for method,c in [('bh',1),('by',sum(1/i for i in range(1,4)))]:
    ps=[x['p_value'] for x in rows]; order=sorted(range(3),key=lambda i:ps[i]); q=[0]*3; current=1
    for rank in range(3,0,-1):
        i=order[rank-1];current=min(current,c*3*ps[i]/rank);q[i]=current
    assert all(math.isclose(q[i],rows[i][method+'_q'],rel_tol=1e-12) for i in range(3))
# Independent explicit pair-sum check against the algebraic cross-day formula.
x=[-.3,.2,.7,-.1]; pair=sum(x[i]*x[j] for i in range(4) for j in range(4) if i!=j)/12
assert math.isclose(pair,(sum(x)**2-sum(a*a for a in x))/12,abs_tol=1e-14)
assert r['outcomes_per_dataset']==r['games_per_dataset']*(3+6)*3==2592
assert r['players_narrow']==r['games_per_dataset']*3 and r['players_wide']==r['games_per_dataset']*6
commit='6dc274670f425202193fa14eeca56bfa336539a6'
subprocess.run(['git','cat-file','-e',commit+':research/codex_buckwild_2026-11-17/lanes/playbook_claims/round_128/PREREG.md'],check=True)
out={'status':'passed','checks':['exact binomial','Wilson intervals','BH/BY','miss accounting','bias arithmetic','cross-day pair identity','sample counts','prereg commit exists'],'limitations':'Verification does not independently rerun or audit random generation or coverage simulation.'}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))

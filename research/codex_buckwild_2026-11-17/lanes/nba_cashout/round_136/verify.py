#!/usr/bin/env python3
"""Independent fixed-value checks against the published rounded source table."""
import json, math
from pathlib import Path
p=Path(__file__).parent
r=json.loads((p/'results.json').read_text())
checks=[]
def check(name, got, expected, tol=1e-9):
    ok=math.isclose(got, expected, rel_tol=0, abs_tol=tol)
    checks.append({'check':name,'pass':ok,'got':got,'expected':expected})
for row, n, cost, sale, gross in zip(r['positions'],[1000,1014.49,2608.69],[7.91,6.94,5.86],[19.56,18.90,18.21],[.021,.02,.0075]):
    prefix=row['name']
    check(prefix+' net threshold',row['net_exit_threshold']*n,sale)
    check(prefix+' entry stress',row['entry_stress_roi'],(sale-cost-n/100)/(cost+n/100))
    stressed=max(0.,gross-.01)
    check(prefix+' stressed exit net',row['exit_stress_proxy_net'], n*stressed*(1-.07*(1-stressed)))
    check(prefix+' incremental unchanged under entry stress',row['hindsight_sale_minus_hold_per_contract'],sale/n)
check('row costs',r['portfolio']['entry_cost'],20.71)
check('row proceeds',r['portfolio']['net_sale'],56.67)
check('row profit',r['portfolio']['arithmetic_profit'],35.96)
check('published total proceeds',r['portfolio']['source_reported_total_net_sale'],56.66)
check('published total profit',r['portfolio']['source_reported_total_profit'],35.94)
check('three positions, one slate',r['portfolio']['independent_slate_clusters'],1)
check('no forward sample',r['forward_sample'],0)
check('no inference run',r['economic_generalization_tests_run'],0)
out={'passed':sum(x['pass'] for x in checks),'failed':sum(not x['pass'] for x in checks),'checks':checks,'limitation':'Verifies arithmetic only; does not authenticate reported fills, finality, timestamps, source rounding or causal inference.'}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'passed':out['passed'],'failed':out['failed'],'limitation':out['limitation']}))
assert out['failed']==0

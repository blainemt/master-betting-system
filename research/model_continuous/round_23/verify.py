#!/usr/bin/env python3
"""Independent checks of the frozen inputs, paired scores and dependence."""
import collections
import hashlib
import json
import math
import re
from pathlib import Path

root=Path(__file__).resolve().parents[3]
out=Path(__file__).resolve().parent
answer=json.loads((out/'results.json').read_text())
for name,digest in answer['input_sha256'].items():
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest, name
rows=json.loads((root/'research/model_continuous/round_18/results_refreshed.json').read_text())['rows']
assert all(re.match(r'^KXNHLPTS-26NOV\d\d[A-Z]+-',r['ticker']) for r in rows)
assert all(r['date'][5:7]=='11' and r['date'][8:10]==r['ticker'][14:16] for r in rows)
dates=collections.Counter(r['date'] for r in rows)
assert sorted(dates.values()) == sorted(answer['dependence']['night_sizes'])
assert len({r['ticker'].split('-')[1] for r in rows})==answer['cohort']['games']
for date in [None,*sorted(dates)]:
    rs=[r for r in rows if date is None or r['date']==date]
    a=answer['cohort'] if date is None else answer['per_night'][date]
    assert a['n']==len(rs) and a['wins']==sum(r['hit'] for r in rs)
    b=math.fsum((r['p']-r['hit'])**2-(r['ask']-r['hit'])**2 for r in rs)/len(rs)
    l=math.fsum(math.log((r['ask'] if r['hit'] else 1-r['ask'])/(r['p'] if r['hit'] else 1-r['p'])) for r in rs)/len(rs)
    assert abs(b-a['brier_delta'])<1e-12 and abs(l-a['ll_delta'])<1e-12
zs={d:[(r['hit']-r['p'])/math.sqrt(r['p']*(1-r['p'])) for r in rows if r['date']==d] for d in dates}
num=math.fsum(2*x*y for z in zs.values() for i,x in enumerate(z) for y in z[i+1:])
den=math.fsum((len(z)-1)*x*x for z in zs.values() for x in z)
rho=num/den
assert abs(rho-answer['dependence']['rho'])<1e-12
n=len(rows); eff=n*n/(n+rho*sum(m*(m-1) for m in dates.values()))
assert abs(eff-answer['dependence']['effective_size'])<1e-9
assert answer['total']['paired_eligible_legs']==0 and answer['total']['with_per_leg_observation_timestamp']==0
print('Verified hashes, cohort, ticker dates, paired scores, residual correlation and effective size.')

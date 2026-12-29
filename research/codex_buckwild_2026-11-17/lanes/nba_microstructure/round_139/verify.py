#!/usr/bin/env python3
"""Independent raw-field and mathematical check; does not authenticate the venue."""
import gzip
import hashlib
import json
import math
from pathlib import Path
H=Path(__file__).resolve().parent
with gzip.open(H/'capture_dec01.json.gz','rt') as f: cap=json.load(f)
cohort=json.loads((H/'cohort_dec01.json').read_text())
assert cap['prereg_sha256']==hashlib.sha256((H/'PREREG.md').read_bytes()).hexdigest()
assert cohort['summary']['capture_sha256']==hashlib.sha256((H/'capture_dec01.json.gz').read_bytes()).hexdigest()
assert not cap['errors']
events={e['event_ticker']:e for r in cap['reads'][1:] for e in r.get('body',{}).get('events',[])}
checks=3
for row in cohort['rows']:
    event=events[row['event']]
    by_ticker={m['ticker']:m for m in event['markets']}
    assert len(by_ticker)==2
    widths=[]
    for side in ('A','B'):
        actual=row[side]; raw=by_ticker[actual['ticker']]
        for name,field in (('ask','yes_ask_dollars'),('bid','yes_bid_dollars'),('ask_size','yes_ask_size_fp'),('bid_size','yes_bid_size_fp')):
            assert math.isclose(actual[name],float(raw[field]),abs_tol=1e-12); checks+=1
        assert actual['bid']<=actual['ask'] and actual['bid_size']>0 and actual['ask_size']>0; checks+=1
        assert math.isclose(float(raw['no_ask_dollars']),1-actual['bid'],abs_tol=1e-12); checks+=1
        widths.append(actual['ask']-actual['bid'])
    a,b=row['A'],row['B']
    p0=((a['ask']+a['bid'])/2+1-(b['ask']+b['bid'])/2)/2
    p0=max(.01,min(.99,p0))
    sign=(widths[1]>widths[0]+1e-10)-(widths[1]<widths[0]-1e-10)
    assert row['width_sign']==sign and abs(row['p0_A']-p0)<1e-10; checks+=2
    for label,sgn in (('plus',1),('minus',-1)):
        expected=max(.01,min(.99,p0+sgn*.02*sign))
        assert abs(row['p'+label+'_A']-expected)<1e-10; checks+=1
        expected_sides=[]
        for side,prob in (('A',expected),('B',1-expected)):
            p=row[side]['ask']; cost=p+.07*p*(1-p)
            if prob>cost:expected_sides.append(side)
        assert [s['side'] for s in row['signals'][label]]==expected_sides; checks+=1
assert cohort['summary']['counts']['eligible']==len(cohort['rows']); checks+=1
assert cohort['summary']['non_tied_games']==sum(r['width_sign']!=0 for r in cohort['rows']); checks+=1
result={'checks':checks,'status':'passed','limitations':'Checks saved fields, hashes and arithmetic, not selection completeness, source timing, rule compatibility or execution.'}
(H/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))

#!/usr/bin/env python3
"""Reconcile R1231's unchanged inputs and comparator against R1230's independently checked output."""
import json, math, hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[3]
here=Path(__file__).resolve().parent
now=json.loads((here/'results.json').read_text())
old=json.loads((here.parent/'round_1230/results.json').read_text())
checks=0
for path,digest in now['input_hashes'].items():
    assert hashlib.sha256((root/path).read_bytes()).hexdigest()==digest
    checks+=1
for group in ['high']:
    a,b=now[group],old[group]
    for k in ['n','wins','games_proxy','dates']: assert a[k]==b[k]; checks+=1
    for name in ['raw','ask','incumbent']:
        for metric in ['mean_p','hit_minus_p','brier','logloss']:
            assert math.isclose(a[name][metric],b[name][metric],abs_tol=1e-12); checks+=1
    for metric in ['mean_p','hit_minus_p','brier','logloss']:
        assert math.isclose(a['unpenalized'][metric],b['candidate'][metric],abs_tol=1e-12); checks+=1
    for shift in ['paper_0','paper_0.01']:
        for metric in ['cost','net','roi']:
            assert math.isclose(a[shift][metric],b[shift][metric],abs_tol=1e-12); checks+=1
for date,x in now['fits'].items():
    for sport in ['nba','nfl','nhl']:
        w=x['sports'][sport]['weight']; oldw=x['unpenalized_sports'][sport]['weight']
        assert -1e-12<=w<=oldw+1e-12<=1+1e-12
        assert math.isclose(oldw,old['fits'][date]['sports'][sport]['weight'],abs_tol=1e-11); checks+=2
print(json.dumps({'checks':checks,'status':'passed','scope':'input hashes, R1230 comparator and count reconciliation, and expected regularization direction; candidate objective separately checked by bounded optimizer in score.py'}))

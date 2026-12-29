#!/usr/bin/env python3
"""Independently validate the saved delta, its receipts and paired summaries."""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import random
from collections import Counter
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
FREEZE = ROOT / 'research/model_continuous/freeze_2026-12-01'
parser = argparse.ArgumentParser()
parser.add_argument('--previous', type=Path, default=BASE / 'previous_cumulative.json')
parser.add_argument('--delta', type=Path, default=BASE / 'delta.json.gz')
parser.add_argument('--output', type=Path, default=BASE / 'verification.json')
args = parser.parse_args()
OLD = args.previous
if args.delta.suffix == '.gz':
    with gzip.open(args.delta, 'rt') as f: delta = json.load(f)
else:
    delta = json.loads(args.delta.read_text())
assert hashlib.sha256((FREEZE/'freeze.csv').read_bytes()).hexdigest() == '1738da0f7fc7a1659354e3fe96383e2ae567f88207f5f803b2f3a3db20f07e88'
assert hashlib.sha256((FREEZE/'FREEZE.md').read_bytes()).hexdigest() == 'f509eab5345ed8b4b6eab3757e846247812762274ce21e51a85dcdcec4949550'
assert hashlib.sha256(OLD.read_bytes()).hexdigest() == delta['previous_cumulative_sha256']
old = json.loads(OLD.read_text())
old['scores'] = old['priced_rows'] + old['unpriced_rows']
prior_grade = ROOT / 'research/model_continuous/round_260/grade.json.gz'
assert hashlib.sha256(prior_grade.read_bytes()).hexdigest() == delta['previous_grade_sha256']
with gzip.open(prior_grade, 'rt') as f: prior = json.load(f)
assert all(r in old['scores'] for r in prior['scores'])
with gzip.open(ROOT / 'research/model_continuous/round_262/delta.json.gz', 'rt') as f: prior_delta = json.load(f)
assert all(r in old['scores'] for r in prior_delta['delta'])
with gzip.open(ROOT / 'research/model_continuous/round_268/delta.json.gz', 'rt') as f: later_delta = json.load(f)
assert all(r in old['scores'] for r in later_delta['delta'])
with gzip.open(ROOT / 'research/model_continuous/round_272/delta.json.gz', 'rt') as f: latest_delta = json.load(f)
assert all(r in old['scores'] for r in latest_delta['delta'])
assert len(old['scores']) == len(prior['scores']) + len(prior_delta['delta']) + len(later_delta['delta']) + len(latest_delta['delta'])
with (FREEZE/'freeze.csv').open(newline='') as f:
    frozen = {r['game_id']: r for r in csv.DictReader(f)}
previous = {r['game_id']:r for r in old['scores']}
new = delta['delta']
assert new and any('ask' in r for r in new)
assert len({r['game_id'] for r in new}) == len(new)
assert not set(previous) & {r['game_id'] for r in new}
time = lambda x: dt.datetime.fromisoformat(x.replace('Z','+00:00'))
normalize = lambda x: ''.join(c for c in str(x or '').casefold() if c.isascii() and c.isalnum())
for check in delta['checks']:
    if check['reason'] == 'away_identity_unverified':
        row = frozen[check['game_id']]
        comp = delta['receipts'][check['game_id']]['summary']['header']['competitions'][0]
        away = next(c for c in comp['competitors'] if c['homeAway']=='away')['team']
        aliases = {normalize(away.get(k)) for k in ('displayName','shortDisplayName','name','location','abbreviation')} - {''}
        assert normalize(row['away']) not in aliases
for s in new:
    row = frozen[s['game_id']]
    receipt = delta['receipts'][s['game_id']]
    doc = receipt['summary']
    assert str(doc['header']['id']) == s['game_id']
    comp = doc['header']['competitions'][0]
    assert comp['status']['type']['name'] == 'STATUS_FINAL' and comp['status']['type']['completed'] and comp['status']['type']['state'] == 'post'
    assert time(comp['date']) == time(row['tip_pt'])
    starts = [p for p in doc['plays'] if p.get('text') == 'Start game' and p.get('period',{}).get('number') == 1 and p.get('clock',{}).get('displayValue') == '20:00' and p.get('wallclock')]
    assert len(starts) == 1 and starts[0]['wallclock'] == s['start_evidence']
    start = time(s['start_evidence'])
    assert start > time('2026-12-01T21:37:19+00:00')
    assert time(row['model_observed_at']) <= time('2026-12-01T21:35:49.684657+00:00') < start
    home = next(c for c in comp['competitors'] if c['homeAway']=='home')
    away = next(c for c in comp['competitors'] if c['homeAway']=='away')
    aliases = lambda c: {normalize(c['team'].get(k)) for k in ('displayName','shortDisplayName','name','location','abbreviation')} - {''}
    assert normalize(row['home']) in aliases(home) and normalize(row['away']) in aliases(away)
    assert s['y'] == int(int(home['score']) > int(away['score']))
    assert s['model_p'] == float(row['model_p']) and s['bucket'] == row['bucket']
    if row['ask']:
        market = receipt['market']
        assert s['ask'] == float(row['ask']) and time(row['ask_observed_at']) < start
        assert market['ticker'] == row['ticker'] and market['status'] in ('settled','finalized')
        assert market['result'] in ('yes','no') and (market['result']=='yes') == bool(s['y'])
        assert time(market['settlement_ts']) > start
        assert normalize(market['yes_sub_title']) in aliases(home)
        rule = market['rules_primary']
        assert rule.casefold().startswith(('if '+market['yes_sub_title']+' wins the ').casefold())
        assert any(len(a)>=4 and a in normalize(rule) for a in aliases(away))
    else:
        assert 'ask' not in s

combined = list(previous.values()) + new
def mean(xs): return sum(xs)/len(xs)
def ll(p,y):
    p = min(1-1e-15,max(1e-15,p))
    return -(y*math.log(p)+(1-y)*math.log(1-p))
fee = {}
for kind in ('priced','unpriced'):
    group = [r for r in combined if ('ask' in r)==(kind=='priced')]
    for bucket in ('all','<70','70-90','>90'):
        z = [r for r in group if bucket == 'all' or r['bucket']==bucket]
        if not z: continue
        m = delta['metrics'][kind]['all'] if bucket=='all' else delta['metrics'][kind]['by_bucket'][bucket]
        expected = {'n':len(z),'hits':sum(r['y'] for r in z),'mean_p':mean([r['model_p'] for r in z]),'hit_minus_p':mean([r['y']-r['model_p'] for r in z]),'model_brier':mean([(r['model_p']-r['y'])**2 for r in z]),'model_log_loss':mean([ll(r['model_p'],r['y']) for r in z])}
        if kind=='priced':
            expected.update(mean_ask=mean([r['ask'] for r in z]),ask_brier=mean([(r['ask']-r['y'])**2 for r in z]),ask_log_loss=mean([ll(r['ask'],r['y']) for r in z]))
            expected['model_minus_ask_brier']=expected['model_brier']-expected['ask_brier']
            expected['model_minus_ask_log_loss']=expected['model_log_loss']-expected['ask_log_loss']
            cost=sum(Decimal(str(r['ask']))+(Decimal('.07')*Decimal(str(r['ask']))*(1-Decimal(str(r['ask'])))).quantize(Decimal('.01'),rounding=ROUND_CEILING) for r in z)
            payout=sum(r['y'] for r in z)
            fee[bucket]={'n':len(z),'cost':str(cost),'payout':payout,'profit':str(Decimal(payout)-cost),'roi':float((Decimal(payout)-cost)/cost)}
        for k,v in expected.items(): assert math.isclose(m[k],v,abs_tol=1e-12), (kind,bucket,k,m[k],v)
        if kind == 'priced' and len(z) >= 10:
            import numpy as np
            rng = random.Random(20261201)
            draws = []
            for _ in range(2000):
                sample = [z[rng.randrange(len(z))] for _ in z]
                draws.append((mean([(r['model_p']-r['y'])**2-(r['ask']-r['y'])**2 for r in sample]), mean([ll(r['model_p'],r['y'])-ll(r['ask'],r['y']) for r in sample]), mean([r['y']-r['model_p'] for r in sample])))
            for i, key in enumerate(('brier_ci','log_loss_ci','hit_minus_p_ci')):
                assert np.allclose(np.percentile([d[i] for d in draws],[2.5,97.5]),m[key],atol=1e-12,rtol=0)
out={'verified':True,'previous_retained':len(previous),'new_priced':sum('ask' in r for r in new),'new_unpriced':sum('ask' not in r for r in new),'checks':dict(Counter(x['reason'] for x in delta['checks'])),'fee_sensitivity':fee,'metrics':delta['metrics']}
args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))

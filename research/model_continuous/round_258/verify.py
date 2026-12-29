#!/usr/bin/env python3
"""Independently reconcile scored rows against the frozen inputs and saved receipts."""
import csv, datetime as dt, gzip, hashlib, json, math
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous/round_258'
freeze = root / 'research/model_continuous/freeze_2026-12-01'
with gzip.open(base / 'grade.json.gz', 'rt') as f:
    d = json.load(f)
rows = {r['game_id']: r for r in csv.DictReader((freeze / 'freeze.csv').open())}
assert hashlib.sha256((freeze / 'freeze.csv').read_bytes()).hexdigest() == '1738da0f7fc7a1659354e3fe96383e2ae567f88207f5f803b2f3a3db20f07e88'
assert hashlib.sha256((freeze / 'FREEZE.md').read_bytes()).hexdigest() == 'f509eab5345ed8b4b6eab3757e846247812762274ce21e51a85dcdcec4949550'
t = lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
commit = t('2026-12-01T21:37:19+00:00')
import importlib.util
spec = importlib.util.spec_from_file_location('score_freeze', root / 'research/model_continuous/round_246/score_freeze.py')
grader = importlib.util.module_from_spec(spec); spec.loader.exec_module(grader)
assert Counter(x['reason'] for x in d['decisions']) == d['decision_counts']
assert len(d['decisions']) == 62 and len({s['game_id'] for s in d['scores']}) == len(d['scores'])
for s in d['scores']:
    r = rows[s['game_id']]; evidence = d['final_receipts'][s['game_id']]
    replay, reason = grader.grade(r, evidence['summary'], evidence['market'])
    assert replay == s and reason == ('priced' if 'ask' in s else 'unpriced')
    assert r['status'] == 'INCLUDED' and r['sport'] == 'NCAAB'
    assert float(r['model_p']) == s['model_p'] and r['bucket'] == s['bucket']
    c = evidence['summary']['header']['competitions'][0]
    assert c['status']['type']['name'] == 'STATUS_FINAL'
    home = next(x for x in c['competitors'] if x['homeAway'] == 'home')
    away = next(x for x in c['competitors'] if x['homeAway'] == 'away')
    assert s['y'] == int(int(home['score']) > int(away['score']))
    start = t(s['start_evidence'])
    assert t(r['model_observed_at']) < start and commit < start
    assert any(p.get('text') == 'Start game' and p.get('wallclock') == s['start_evidence'] for p in evidence['summary']['plays'])
    if 'ask' in s:
        m = evidence['market']
        assert float(r['ask']) == s['ask'] and t(r['ask_observed_at']) < start
        assert m['ticker'] == r['ticker'] and m['status'] in ('settled','finalized')
        assert m['result'] in ('yes','no') and (m['result'] == 'yes') == bool(s['y'])
        assert t(m['settlement_ts']) > start
    else:
        assert not r['ask']

def check_metrics(rows, m):
    assert len(rows) == m['n']
    if not rows: return
    avg = lambda vals: sum(vals)/len(vals)
    ll = lambda p,y: -(y*math.log(max(1e-15,min(1-1e-15,p)))+(1-y)*math.log(1-max(1e-15,min(1-1e-15,p))))
    assert sum(x['y'] for x in rows) == m['hits']
    for key, val in {'mean_p':avg([x['model_p'] for x in rows]), 'hit_minus_p':avg([x['y']-x['model_p'] for x in rows]), 'model_brier':avg([(x['model_p']-x['y'])**2 for x in rows]), 'model_log_loss':avg([ll(x['model_p'],x['y']) for x in rows])}.items():
        assert math.isclose(m[key], val, abs_tol=1e-12)
    if all('ask' in x for x in rows):
        assert math.isclose(m['mean_ask'],avg([x['ask'] for x in rows]),abs_tol=1e-12)
        ab=avg([(x['ask']-x['y'])**2 for x in rows]); al=avg([ll(x['ask'],x['y']) for x in rows])
        assert math.isclose(m['ask_brier'],ab,abs_tol=1e-12) and math.isclose(m['ask_log_loss'],al,abs_tol=1e-12)
        assert math.isclose(m['model_minus_ask_brier'],m['model_brier']-ab,abs_tol=1e-12)
        assert math.isclose(m['model_minus_ask_log_loss'],m['model_log_loss']-al,abs_tol=1e-12)
for kind in ('priced','unpriced'):
    selected=[x for x in d['scores'] if ('ask' in x)==(kind=='priced')]
    check_metrics(selected,d['metrics'][kind]['all'])
    for bucket, m in d['metrics'][kind]['by_bucket'].items():
        check_metrics([x for x in selected if x['bucket']==bucket],m)
with gzip.open(root / 'research/model_continuous/round_257/grade.json.gz', 'rt') as f:
    previous = json.load(f)
old = {x['game_id']: x for x in previous['scores']}
new = {x['game_id']: x for x in d['scores']}
for game_id in old.keys() & new.keys():
    for k in ('model_p','ask','bucket','y','ticker','start_evidence'):
        assert old[game_id].get(k) == new[game_id].get(k), (game_id,k)
# Recompute the frozen whole-game bootstrap independently from the saved scores.
import random, numpy as np
priced = [x for x in d['scores'] if 'ask' in x]
assert len({x['game_id'] for x in priced}) == len(priced)
if len(priced) >= 10:
    rng = random.Random(20261201)
    draws = []
    for _ in range(2000):
        sample = [priced[rng.randrange(len(priced))] for _ in priced]
        avg = lambda values: sum(values) / len(values)
        ll = lambda p,y: -(y*math.log(max(1e-15,min(1-1e-15,p))) + (1-y)*math.log(1-max(1e-15,min(1-1e-15,p))))
        draws.append((avg([(x['model_p']-x['y'])**2-(x['ask']-x['y'])**2 for x in sample]), avg([ll(x['model_p'],x['y'])-ll(x['ask'],x['y']) for x in sample]), avg([x['y']-x['model_p'] for x in sample])))
    for i, key in enumerate(('brier_ci', 'log_loss_ci', 'hit_minus_p_ci')):
        assert np.allclose(np.percentile([z[i] for z in draws], [2.5,97.5]), d['metrics']['priced']['all'][key], atol=1e-12, rtol=0)
assert not (old.keys() - new.keys()), 'prior scored rows missing'
# Descriptive one-contract sensitivity: general 7% taker formula, rounded up per order to the cent; fees and fills are not observed.
from decimal import Decimal, ROUND_CEILING
fee_sensitivity = {}
for bucket in ('all', '<70', '70-90', '>90'):
    subset = [x for x in priced if bucket == 'all' or x['bucket'] == bucket]
    if not subset:
        continue
    cost = sum((Decimal(str(x['ask'])) + (Decimal('.07') * Decimal(str(x['ask'])) * (1 - Decimal(str(x['ask'])))).quantize(Decimal('.01'), rounding=ROUND_CEILING)) for x in subset)
    payout = sum(x['y'] for x in subset)
    fee_sensitivity[bucket] = {'n': len(subset), 'cost_dollars': str(cost), 'payout_dollars': str(payout), 'profit_dollars': str(Decimal(payout) - cost), 'roi': float((Decimal(payout) - cost) / cost)}
print(json.dumps({'verified':True,'fee_sensitivity':fee_sensitivity,'scored_games':len(d['scores']),'old_games':len(old),'retained_old':len(old.keys() & new.keys()),'missing_old':sorted(old.keys()-new.keys()),'new_priced':sum('ask' in new[k] for k in new.keys()-old.keys()),'new_unpriced':sum('ask' not in new[k] for k in new.keys()-old.keys()),'decisions':d['decision_counts'],'metrics':d['metrics']},indent=2))

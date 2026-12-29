#!/usr/bin/env python3
"""Independently reconcile scored rows against the frozen inputs and saved receipts."""
import csv, datetime as dt, gzip, hashlib, json, math
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous/round_247'
freeze = root / 'research/model_continuous/freeze_2026-12-01'
with gzip.open(base / 'grade.json.gz', 'rt') as f:
    d = json.load(f)
rows = {r['game_id']: r for r in csv.DictReader((freeze / 'freeze.csv').open())}
assert hashlib.sha256((freeze / 'freeze.csv').read_bytes()).hexdigest() == '1738da0f7fc7a1659354e3fe96383e2ae567f88207f5f803b2f3a3db20f07e88'
assert hashlib.sha256((freeze / 'FREEZE.md').read_bytes()).hexdigest() == 'f509eab5345ed8b4b6eab3757e846247812762274ce21e51a85dcdcec4949550'
t = lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
commit = t('2026-12-01T21:37:19+00:00')
assert Counter(x['reason'] for x in d['decisions']) == d['decision_counts']
assert len(d['decisions']) == 62 and len({s['game_id'] for s in d['scores']}) == len(d['scores'])
for s in d['scores']:
    r = rows[s['game_id']]; evidence = d['final_receipts'][s['game_id']]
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
        ab=avg([(x['ask']-x['y'])**2 for x in rows]); al=avg([ll(x['ask'],x['y']) for x in rows])
        assert math.isclose(m['ask_brier'],ab,abs_tol=1e-12) and math.isclose(m['ask_log_loss'],al,abs_tol=1e-12)
        assert math.isclose(m['model_minus_ask_brier'],m['model_brier']-ab,abs_tol=1e-12)
        assert math.isclose(m['model_minus_ask_log_loss'],m['model_log_loss']-al,abs_tol=1e-12)
for kind in ('priced','unpriced'):
    selected=[x for x in d['scores'] if ('ask' in x)==(kind=='priced')]
    check_metrics(selected,d['metrics'][kind]['all'])
    for bucket, m in d['metrics'][kind]['by_bucket'].items():
        check_metrics([x for x in selected if x['bucket']==bucket],m)
print(json.dumps({'verified':True,'scored_games':len(d['scores']),'decisions':d['decision_counts'],'metrics':d['metrics']},indent=2))

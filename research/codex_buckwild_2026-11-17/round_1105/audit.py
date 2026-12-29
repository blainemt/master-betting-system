#!/usr/bin/env python3
"""Audit the already published Dec 1 CBB cumulative score, without polling."""
import csv, datetime as dt, hashlib, io, json, math, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2].parent
BASE = ROOT / 'research/model_continuous'
score_bytes = (BASE / 'freeze_cumulative/score.json').read_bytes()
score = json.loads(score_bytes)
freeze_bytes = (BASE / 'freeze_2026-12-01/freeze.csv').read_bytes()
freeze_sha = hashlib.sha256(freeze_bytes).hexdigest()
assert freeze_sha == '1738da0f7fc7a1659354e3fe96383e2ae567f88207f5f803b2f3a3db20f07e88'
assert hashlib.sha256(subprocess.check_output(['git', 'show', '669514fd:research/model_continuous/freeze_2026-12-01/freeze.csv'], cwd=ROOT)).hexdigest() == freeze_sha
assert score['freeze_commit'] == '669514fd086de6d44d9272661e976e8da73f172b'
rows = list(csv.DictReader(io.StringIO(freeze_bytes.decode())))
frozen = {x['game_id']: x for x in rows if x['sport'] == 'NCAAB' and x['status'] == 'INCLUDED'}
assert len(frozen) == sum(x['sport'] == 'NCAAB' and x['status'] == 'INCLUDED' for x in rows)
priced = score['priced_rows']
unpriced = score['unpriced_rows']
assert len({r['game_id'] for r in priced + unpriced}) == len(priced) + len(unpriced)
parse = lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
commit = parse('2026-12-01T13:37:19-08:00')
cutoff = parse('2026-12-01T21:35:49.684657+00:00')
for r in priced:
 f = frozen[r['game_id']]
 assert f['ticker'] == r['ticker'] and f['side'] == 'YES' and f['bucket'] == r['bucket']
 assert float(f['model_p']) == r['model_p'] and float(f['ask']) == r['ask']
 assert 0 < r['model_p'] < 1 and 0 < r['ask'] < 1
 assert r['y'] in (0, 1) and r['home_score'] != r['away_score']
 assert (r['home_score'] > r['away_score']) == bool(r['y'])
 assert r['market_status'] == 'finalized' and r['market_result'] == ('yes' if r['y'] else 'no')
 assert parse(r['start_evidence']) > commit
 assert parse(f['model_observed_at']) <= cutoff and parse(f['ask_observed_at']) <= cutoff
 assert parse(r['market_settlement_ts']) > parse(r['start_evidence'])

def metrics(a):
 n = len(a)
 if not n: return {'n': 0}
 mean = lambda vals: sum(vals) / n
 ll = lambda p, y: -(y*math.log(p) + (1-y)*math.log1p(-p))
 cost = sum(r['ask'] + .07*r['ask']*(1-r['ask']) for r in a)
 profit = sum(r['y'] for r in a) - cost
 return {'n':n,'hits':sum(r['y'] for r in a), 'mean_p':mean([r['model_p'] for r in a]),
  'mean_ask':mean([r['ask'] for r in a]),'model_brier':mean([(r['model_p']-r['y'])**2 for r in a]),
  'ask_brier':mean([(r['ask']-r['y'])**2 for r in a]),
  'model_log_loss':mean([ll(r['model_p'],r['y']) for r in a]),
  'ask_log_loss':mean([ll(r['ask'],r['y']) for r in a]),
  'paper_fee_proxy_cost':cost,'paper_profit':profit,'paper_roi':profit/cost}
computed = {'all': metrics(priced), 'by_bucket': {b:metrics([r for r in priced if r['bucket']==b]) for b in ('<70','70-90','>90')}}
for field in ('n','hits','mean_p','mean_ask','model_brier','ask_brier','model_log_loss','ask_log_loss'):
 assert abs(computed['all'][field] - score['metrics']['priced']['all'][field]) < 1e-12, field
out = {'score_sha256':hashlib.sha256(score_bytes).hexdigest(),'score_as_of_utc':score['as_of_utc'],
 'freeze_sha256':freeze_sha,'priced':computed,'unpriced_count':len(unpriced),'freeze_included_cbb':len(frozen),
 'limitations':'Published cumulative rows and timing fields checked against freeze; source receipts, market execution, actual fee, and independent clocks not reauthenticated.'}
print(json.dumps(out, indent=2, sort_keys=True))

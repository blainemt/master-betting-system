#!/usr/bin/env python3
"""Count newly scoreable frozen games without printing outcomes or computing metrics."""
import csv
import datetime as dt
import gzip
import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[3]
freeze = root / 'research/model_continuous/freeze_2026-12-01'
now = dt.datetime.now(dt.timezone.utc)
if now < dt.datetime.fromisoformat('2026-12-02T07:16:00.410332+00:00'):
    raise RuntimeError('30 minutes have not elapsed since round 285 poll')
for name, digest in {'freeze.csv':'1738da0f7fc7a1659354e3fe96383e2ae567f88207f5f803b2f3a3db20f07e88','FREEZE.md':'f509eab5345ed8b4b6eab3757e846247812762274ce21e51a85dcdcec4949550'}.items():
    if hashlib.sha256((freeze/name).read_bytes()).hexdigest() != digest:
        raise RuntimeError('freeze seal mismatch')
spec = importlib.util.spec_from_file_location('grader', root/'research/model_continuous/round_246/score_freeze.py')
grader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grader)
with gzip.open(root/'research/model_continuous/round_260/grade.json.gz','rt') as f:
    old = json.load(f)
with (freeze/'freeze.csv').open(newline='') as f:
    rows = {r['game_id']:r for r in csv.DictReader(f)}
cumulative = json.loads((root/'research/model_continuous/freeze_cumulative/score.json').read_text())
prior = cumulative['priced_rows'] + cumulative['unpriced_rows']
previous = {r['game_id']:r for r in prior}
assert len(previous) == len(prior)
assert all(previous.get(r['game_id']) == r for r in old['scores'])
counts = Counter()
for decision in old['decisions']:
    if decision['reason'] not in ('not_final','market_not_terminal_binary','missing_market','fetch_or_parse_failed','scheduled_tip_not_reached'):
        continue
    row = rows[decision['game_id']]
    if row['game_id'] in previous:
        continue
    try:
        summary = grader.get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+row['game_id'])
        if not summary['header']['competitions'][0]['status']['type'].get('completed'):
            counts['not_final'] += 1
            continue
        market = grader.get('https://api.elections.kalshi.com/trade-api/v2/markets/'+row['ticker']).get('market') if row['ask'] and row['ticker'] else None
        score, reason = grader.grade(row, summary, market)
        counts[reason] += 1
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        counts['fetch_or_parse_failed'] += 1
print(json.dumps({'checked_at_utc':now.isoformat(),'checks':dict(counts),'new_priced':counts['priced'],'new_unpriced':counts['unpriced']},indent=2))

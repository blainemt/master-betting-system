#!/usr/bin/env python3
"""Verify prior ESPN-only recovered Dec 1 games against exact Kalshi markets."""
import csv
import datetime as dt
import hashlib
import gzip
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
freeze = ROOT / 'research/model_continuous/freeze_2026-12-01/freeze.csv'
prior = ROOT / 'research/codex_manager/cbb_identity_regrade/score.json'
prereg = OUT / 'PREREG.md'
spec = importlib.util.spec_from_file_location('grader', ROOT / 'research/model_continuous/cbb_identity_grader.py')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
g.COMMIT_AT = '2026-12-01T21:37:19+00:00'
g.CUTOFF = '2026-12-01T21:35:49.684657+00:00'
g.GAME_DAY = '2026-12-01'
with freeze.open(newline='') as f:
    by_id = {r['game_id']: r for r in csv.DictReader(f)}
old = json.loads(prior.read_text())
assert hashlib.sha256(freeze.read_bytes()).hexdigest() == old['sources']['freeze_sha256']
items = [r for r in old['recovered'] if 'ask' in r]
assert len({r['game_id'] for r in items}) == len(items)
receipts = []
for previous in items:
    game_id = previous['game_id']
    row = by_id[game_id]
    assert row['ticker'] == previous['ticker']
    result = {'game_id': game_id, 'ticker': row['ticker'], 'prior': previous, 'frozen_row': row}
    try:
        summary = g.get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=' + game_id)
        market = g.get('https://api.elections.kalshi.com/trade-api/v2/markets/' + row['ticker'])['market']
        score, reason = g.grade(row, summary, market)
        result.update(summary=summary, market=market, reason=reason, score=score)
        if score:
            result['prior_matches'] = all(score[k] == previous[k] for k in ('game_id','ticker','model_p','ask','y','home_score','away_score'))
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        result.update(reason='fetch_or_parse_failed', error=type(e).__name__)
    receipts.append(result)
obj = {'checked_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
       'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (freeze, prior, prereg, Path(g.__file__))},
       'receipts': receipts}
with (OUT / 'recovered_market_verification.json.gz').open('xb') as raw:
    with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as f:
        f.write((json.dumps(obj, indent=2, allow_nan=False)+'\n').encode())
print(json.dumps({'n': len(receipts), 'reasons': {reason: sum(x['reason']==reason for x in receipts) for reason in sorted({x['reason'] for x in receipts})},
                  'matches': sum(x.get('prior_matches') is True for x in receipts),
                  'disagreements': sum(x.get('prior_matches') is False for x in receipts)}, indent=2))

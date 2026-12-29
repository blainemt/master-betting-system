#!/usr/bin/env python3
"""Poll only previously unfinalized frozen games, after the queue's interval."""
import csv
import datetime as dt
import gzip
import hashlib
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
FREEZE = ROOT / 'research/model_continuous/freeze_2026-12-01'
OLD = ROOT / 'research/model_continuous/round_260/grade.json.gz'
CUMULATIVE = ROOT / 'research/model_continuous/freeze_cumulative/score.json'
spec = importlib.util.spec_from_file_location('grader', ROOT / 'research/model_continuous/cbb_identity_grader.py')
grader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grader)
grader.COMMIT = '669514fd086de6d44d9272661e976e8da73f172b'
grader.COMMIT_AT = '2026-12-01T21:37:19+00:00'
grader.CUTOFF = '2026-12-01T21:35:49.684657+00:00'
grader.GAME_DAY = '2026-12-01'

def main():
    now = dt.datetime.now(dt.timezone.utc)
    if now < dt.datetime.fromisoformat('2026-12-02T14:54:27+00:00'):
        raise RuntimeError('30 minutes have not elapsed since the previous poll')
    for name, digest in {'freeze.csv':'1738da0f7fc7a1659354e3fe96383e2ae567f88207f5f803b2f3a3db20f07e88', 'FREEZE.md':'f509eab5345ed8b4b6eab3757e846247812762274ce21e51a85dcdcec4949550'}.items():
        assert hashlib.sha256((FREEZE / name).read_bytes()).hexdigest() == digest
    with gzip.open(OLD, 'rt') as f:
        old = json.load(f)
    with (FREEZE / 'freeze.csv').open(newline='') as f:
        rows = {r['game_id']: r for r in csv.DictReader(f)}
    cumulative = json.loads(CUMULATIVE.read_text())
    prior_scores = cumulative['priced_rows'] + cumulative['unpriced_rows']
    previous = {r['game_id']: r for r in prior_scores}
    recovered = {r['game_id'] for r in json.loads((ROOT / 'research/codex_manager/cbb_identity_regrade/score.json').read_text())['recovered']}
    assert len(recovered) == 12
    assert len(previous) == len(prior_scores)
    assert all(previous.get(r['game_id']) == r for r in old['scores'])
    checks, delta, receipts = [], [], {}
    for d in old['decisions']:
        if 'identity' not in d['reason'] and d['reason'] not in ('not_final', 'market_not_terminal_binary', 'missing_market', 'fetch_or_parse_failed', 'scheduled_tip_not_reached'):
            continue
        row = rows[d['game_id']]
        if row['game_id'] in previous or row['game_id'] in recovered or row['game_id'] in {'401929177', '401917553'}:
            continue
        try:
            s = grader.get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=' + row['game_id'])
            if not s['header']['competitions'][0]['status']['type'].get('completed'):
                checks.append({'game_id': row['game_id'], 'reason':'not_final'})
                continue
            m = grader.get('https://api.elections.kalshi.com/trade-api/v2/markets/' + row['ticker']).get('market') if row['ask'] and row['ticker'] else None
            score, reason = grader.grade(row, s, m)
            checks.append({'game_id': row['game_id'], 'reason':reason, **({'freeze_home': row['home'], 'freeze_away': row['away'], 'espn_names': {c['homeAway']: c['team'].get('displayName', '') for c in s['header']['competitions'][0]['competitors']} } if 'identity' in reason else {})})
            receipts[row['game_id']] = {'summary':s, 'market':m}
            if score:
                delta.append(score)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
            checks.append({'game_id': row['game_id'], 'reason':'fetch_or_parse_failed', 'error':type(e).__name__})
    priced = sum('ask' in r for r in delta)
    print(json.dumps({'checked_at_utc':now.isoformat(),'checks':Counter(c['reason'] for c in checks), 'new_priced':priced, 'new_unpriced':len(delta)-priced}, indent=2))
    if not priced:
        (OUT / 'NOTES.md').write_text('WAITING: next scoreable newly final priced game in the sealed December 1 cohort. No cumulative score was rewritten.\n')
        return
    combined = prior_scores + delta
    assert len(combined) == len({r['game_id'] for r in combined})
    metrics = {}
    for label in ('priced', 'unpriced'):
        subset = [r for r in combined if ('ask' in r) == (label == 'priced')]
        groups = defaultdict(list)
        for r in subset:
            groups[r['bucket']].append(r)
        metrics[label] = {'all':grader.metrics(subset), 'by_bucket':{k:grader.metrics(v) for k,v in sorted(groups.items())}}
    obj = {'checked_at_utc':now.isoformat(), 'previous_grade_sha256':hashlib.sha256(OLD.read_bytes()).hexdigest(), 'previous_cumulative_sha256':hashlib.sha256(CUMULATIVE.read_bytes()).hexdigest(), 'checks':checks, 'delta':delta, 'receipts':receipts, 'metrics':metrics}
    with (OUT / 'delta.json.gz').open('xb') as raw:
        with gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as f:
            f.write((json.dumps(obj, separators=(',', ':'), allow_nan=False)+'\n').encode())

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Check saved frozen-cohort gate; do not fetch outcomes or rewrite scores."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous'
paths = {
    'old_grade': base / 'round_260/grade.json.gz',
    'cumulative': base / 'freeze_cumulative/score.json',
    'recovered': root / 'research/codex_manager/cbb_identity_regrade/score.json',
    'poll': base / 'round_346/poll.json',
    'freeze': base / 'freeze_2026-12-02/freeze.csv',
    'grades': root / 'research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl',
}
with gzip.open(paths['old_grade'], 'rt') as f:
    old = json.load(f)
score = json.loads(paths['cumulative'].read_text())
previous = {r['game_id'] for r in score['priced_rows'] + score['unpriced_rows']}
recovered = {r['game_id'] for r in json.loads(paths['recovered'].read_text())['recovered']}
retry = {'not_final', 'market_not_terminal_binary', 'missing_market', 'fetch_or_parse_failed', 'scheduled_tip_not_reached'}
remaining = [r['game_id'] for r in old['decisions'] if ('identity' in r['reason'] or r['reason'] in retry) and r['game_id'] not in previous | recovered | {'401929177', '401917553'}]
poll = json.loads(paths['poll'].read_text())
with paths['freeze'].open(newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED']
now = dt.datetime.now(dt.timezone.utc)
earliest = min(dt.datetime.fromisoformat(r['tip_pt']).astimezone(dt.timezone.utc) for r in rows)
sha = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in paths.items()}
assert len(remaining) == len(set(remaining)) == 5
assert poll['checks'] == {'away_identity_unverified': 3, 'home_identity_unverified': 2}
assert poll['new_priced'] == poll['new_unpriced'] == 0
assert sha['grades'] == '775acdefbae08f441f4881336d53e68d046c3afd7e11f3b5cb8a99a7240264ed'
assert sha['freeze'] == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
assert sha['cumulative'] == '038db74c2c1e9c1fb9e4464ac71ce72c6c8ae1bd435d3612cc8efe1e37d858f1'
assert len(rows) == 71 and sum(bool(r['ask']) for r in rows) == 54
result = {'checked_at_utc': now.isoformat(), 'remaining_dec1_ids': remaining, 'last_poll': poll, 'dec2_included':len(rows), 'dec2_with_ask':sum(bool(r['ask']) for r in rows), 'earliest_recorded_tip_utc':earliest.isoformat(), 'before_earliest_recorded_tip':now < earliest, 'sha256':sha}
Path(__file__).with_name('gate.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))

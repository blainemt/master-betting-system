#!/usr/bin/env python3
"""Verify the saved poll gate and the frozen schedule, without fetching outcomes."""
import csv
import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous'
old_path = base / 'round_260/grade.json.gz'
cumulative_path = base / 'freeze_cumulative/score.json'
recovered_path = root / 'research/codex_manager/cbb_identity_regrade/score.json'
poll_path = base / 'round_346/poll.json'
freeze_path = base / 'freeze_2026-12-02/freeze.csv'
with gzip.open(old_path, 'rt') as f:
    old = json.load(f)
scores = json.loads(cumulative_path.read_text())
previous = {x['game_id'] for x in scores['priced_rows'] + scores['unpriced_rows']}
recovered = {x['game_id'] for x in json.loads(recovered_path.read_text())['recovered']}
retry = {'not_final', 'market_not_terminal_binary', 'missing_market', 'fetch_or_parse_failed', 'scheduled_tip_not_reached'}
remaining = [x['game_id'] for x in old['decisions']
             if ('identity' in x['reason'] or x['reason'] in retry)
             and x['game_id'] not in previous | recovered | {'401929177', '401917553'}]
poll = json.loads(poll_path.read_text())
assert len(remaining) == len(set(remaining)) == 5
assert poll['checks'] == {'away_identity_unverified': 3, 'home_identity_unverified': 2}
assert poll['new_priced'] == poll['new_unpriced'] == 0
with freeze_path.open(newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED']
earliest = min(datetime.fromisoformat(r['tip_pt']).astimezone(timezone.utc) for r in rows)
assert len(rows) == 71 and sum(bool(r['ask']) for r in rows) == 54
assert earliest.isoformat() == '2026-12-02T16:00:00+00:00'
now = datetime.now(timezone.utc)
paths = [old_path, cumulative_path, recovered_path, poll_path, freeze_path,
         base / 'freeze_2026-12-02/FREEZE.md', base / 'round_346/check_delta.py']
result = {'verified_at_utc': now.isoformat(), 'checked_before_earliest_tip': now < earliest,
          'remaining_dec1_candidate_ids': remaining, 'preceding_poll': poll,
          'dec2_frozen_games': len(rows), 'dec2_priced_games': sum(bool(r['ask']) for r in rows),
          'earliest_dec2_recorded_tip_utc': earliest.isoformat(),
          'sha256': {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
out = Path(__file__).with_name('gate_verification.json')
out.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))

#!/usr/bin/env python3
"""Offline check of the sealed freeze against previously saved receipts."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

base = Path(__file__).resolve().parents[1]
out = Path(__file__).resolve().parent
freeze = base / 'freeze_2026-12-02/freeze.csv'
protocol = base / 'freeze_2026-12-02/FREEZE.md'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(freeze) == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
assert sha(protocol) == 'edbcad8fe7b51ef17004d02b677a3b13e51dd90b15bd19b8ba1086a838bda177'
with freeze.open(newline='') as f:
    included = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED']
priced = [r for r in included if r['ask']]
assert len({r['game_id'] for r in priced}) == len(priced)
old_gate = json.loads((base / 'round_380/gate.json').read_text())
old_exchange = json.loads((base / 'round_380/settlement_check.json').read_text())
with gzip.open(base / 'round_372/delta.json.gz', 'rt') as f:
    scored = {r['game_id'] for r in json.load(f)['scores']}
assert scored == {'401912233'}
assert old_exchange['game_id'] == '401918989'
assert old_exchange['checks'] == [{'game_id': '401918989', 'reason': 'saturated_probability_excluded'}]
assert old_exchange['scores'] == []
assert old_exchange['market']['status'] == 'finalized'
assert float(next(r for r in priced if r['game_id'] == '401918989')['model_p']) >= .95
assert old_gate['freeze_sha256'] == old_exchange['freeze_sha256'] == sha(freeze)
now = dt.datetime.now(dt.timezone.utc)
tip = lambda r: dt.datetime.fromisoformat(r['tip_pt'])
due = [r for r in priced if tip(r) <= now]
future = [r for r in priced if tip(r) > now]
assert {r['game_id'] for r in due} == scored | {'401918989'}
assert {r['game_id'] for r in old_gate['statuses']} == {r['game_id'] for r in due}
assert all(r['state'] == 'post' and r['completed'] is True for r in old_gate['statuses'])
next_tip = min(tip(r) for r in future)
receipt = {
    'checked_at_utc': now.isoformat(),
    'freeze_sha256': sha(freeze),
    'protocol_sha256': sha(protocol),
    'included': len(included), 'priced': len(priced),
    'recorded_tip_reached': len(due), 'future_recorded_tip': len(future),
    'prior_scored_game_ids': sorted(scored),
    'previously_guard_excluded_game_ids': ['401918989'],
    'next_recorded_tip': next_tip.isoformat(),
    'next_recorded_tip_game_ids': sorted(r['game_id'] for r in future if tip(r) == next_tip),
    'previous_status_checked_at_utc': old_gate['checked_at_utc'],
    'previous_exchange_checked_at_utc': old_exchange['checked_at_utc'],
    'new_status_or_exchange_queries': 0, 'new_scored_comparisons': 0,
    'limits': 'Recorded tips do not verify actual schedules; saved external status and settlement are not independently authenticated.'
}
(out / 'gate_check.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))

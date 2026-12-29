#!/usr/bin/env python3
"""Reconcile the saved status-only gate against the unchanged frozen schedule."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
freeze = root / 'research/model_continuous/freeze_2026-12-02/freeze.csv'
gate = json.loads(Path(__file__).with_name('gate.json').read_text())
assert hashlib.sha256(freeze.read_bytes()).hexdigest() == gate['freeze_sha256']
assert gate['freeze_sha256'] == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
with freeze.open(newline='') as f:
    included = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED']
priced = [r for r in included if r['ask']]
now = dt.datetime.fromisoformat(gate['checked_at_utc'])
due = [r for r in priced if dt.datetime.fromisoformat(r['tip_pt']) <= now]
assert len(included) == gate['included'] == 71
assert len(priced) == gate['priced'] == 54
assert len(due) == gate['priced_recorded_tip_reached'] == 1
assert len(priced) - len(due) == gate['not_yet_due_priced'] == 53
assert [r['game_id'] for r in due] == [s['game_id'] for s in gate['statuses']]
assert gate['statuses'][0]['completed'] is False
assert gate['statuses'][0]['state'] == 'in'
print('Verified frozen-schedule counts, fingerprint, and recorded non-final status; no outcomes fetched.')

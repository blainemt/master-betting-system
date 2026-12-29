#!/usr/bin/env python3
"""Independently reconcile a status receipt with the frozen eligible universe."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous'
out = Path(__file__).resolve().parent
freeze = base / 'freeze_2026-12-02/freeze.csv'
gate = json.loads((out / 'gate.json').read_text())
assert hashlib.sha256(freeze.read_bytes()).hexdigest() == gate['freeze_sha256']
with freeze.open(newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED']
prior = set()
for round_number in (372, 425):
    with gzip.open(base / f'round_{round_number}/delta.json.gz', 'rt') as f:
        prior.update(r['game_id'] for r in json.load(f)['scores'])
prior.update(r['game_id'] for r in json.loads((base / 'round_426/verified_delta.json').read_text())['scores'])
assert prior == set(gate['prior_scored_ids'])
excluded = {'401918989', '401909518', '401925842', '401919202', '401921268', '401921877', '401926146', '401911036', '401911037', '401919203', '401920078', '401922233'}
assert excluded == set(gate['prior_guard_excluded_ids'])
when = dt.datetime.fromisoformat(gate['checked_at_utc'])
assert when >= dt.datetime.fromisoformat('2026-12-03T02:38:00+00:00')
priced = [r for r in rows if r['ask']]
due = [r for r in priced if dt.datetime.fromisoformat(r['tip_pt']) <= when]
targets = {r['game_id'] for r in due} - prior - excluded
actual = gate['status_checked']
assert len(actual) == len({r['game_id'] for r in actual}) and targets == {r['game_id'] for r in actual}
assert gate['included'] == len(rows) and gate['priced'] == len(priced) and gate['priced_tips_reached'] == len(due)
assert set(gate['new_final_ids']) == {r['game_id'] for r in actual if r.get('completed') is True}
print(json.dumps({'gate_checked_at_utc': when.isoformat(), 'due': len(due), 'checked': len(actual),
                  'final': len(gate['new_final_ids']), 'errors': sum('error' in r for r in actual)}, indent=2))

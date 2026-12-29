#!/usr/bin/env python3
"""Reconcile the saved status, exclusion and prior score without network calls."""
import csv
import gzip
import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous'
out = Path(__file__).resolve().parent
sys.path.insert(0, str(base / 'round_376'))
from select_new_finals import select_new_finals
freeze = base / 'freeze_2026-12-02/freeze.csv'
gate = json.loads((out / 'gate.json').read_text())
receipt = json.loads((out / 'settlement_check.json').read_text())
assert hashlib.sha256(freeze.read_bytes()).hexdigest() == gate['freeze_sha256'] == receipt['freeze_sha256']
with freeze.open(newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED' and r['ask']]
with gzip.open(base / 'round_372/delta.json.gz', 'rt') as f:
    prior = {r['game_id'] for r in json.load(f)['scores']}
assert prior == {'401912233'}
selected = select_new_finals([r['game_id'] for r in rows], gate['statuses'], prior)
assert selected == [receipt['game_id']] == ['401918989']
row = next(r for r in rows if r['game_id'] == selected[0])
assert row['ticker'] == receipt['ticker'] and row['model_p'] == receipt['frozen_model_p'] and row['ask'] == receipt['frozen_ask']
assert float(row['model_p']) >= .95
assert receipt['espn_status']['completed'] and receipt['espn_status']['state'] == 'post'
assert receipt['market']['status'] == 'finalized' and receipt['market']['result'] == 'yes' and receipt['market']['settlement_ts']
assert receipt['checks'] == [{'game_id': selected[0], 'reason': 'saturated_probability_excluded'}] and receipt['scores'] == []
assert receipt['gate_checked_at_utc'] == gate['checked_at_utc']
t = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
assert t(receipt['checked_at_utc']) >= t('2026-12-02T19:30:22+00:00')
assert timedelta(0) <= t(receipt['checked_at_utc']) - t(gate['checked_at_utc']) < timedelta(minutes=10)
print('Prior-score exclusion, fresh status, terminal receipt and probability rejection reconciled; external feeds not independently authenticated.')

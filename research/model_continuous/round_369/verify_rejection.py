#!/usr/bin/env python3
"""Reconcile the no-score decision with the saved source and freeze evidence."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = Path(__file__).resolve().parent
freeze = root / 'research/model_continuous/freeze_2026-12-02'
assert hashlib.sha256((freeze / 'freeze.csv').read_bytes()).hexdigest() == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
assert hashlib.sha256((freeze / 'evidence.json').read_bytes()).hexdigest() == 'e4cf26464cf69a93131faad67035c9c92ae186981c1dbd5c648cdd01110eaaf8'
row = next(r for r in csv.DictReader((freeze / 'freeze.csv').open()) if r['game_id'] == '401912233')
source = json.loads((freeze / 'evidence.json').read_text())['evidence'][row['game_id']]
with gzip.open(out / 'delta.json.gz', 'rt') as f:
    result = json.load(f)
assert result['checks'] == [{'game_id': row['game_id'], 'reason': 'market_not_terminal_binary'}]
assert result['scores'] == [] and result['metrics'] == {'n': 0}
receipt = result['receipts'][row['game_id']]
comp = receipt['summary']['header']['competitions'][0]
market = receipt['market']
assert comp['status']['type']['completed'] and comp['status']['type']['name'] == 'STATUS_FINAL'
assert market['ticker'] == row['ticker'] and market['status'] == 'active' and market['result'] == '' and market.get('settlement_ts') is None
assert source['forecast']['observed_at'] == row['model_observed_at'] and source['forecast']['p_home_win'] == float(row['model_p'])
assert source['ask']['observed_at'] == row['ask_observed_at'] and float(source['ask']['yes_ask_dollars']) == float(row['ask'])
assert source['ask']['ticker'] == row['ticker'] and source['mapping']['ticker'] == row['ticker']
starts = [p['wallclock'] for p in receipt['summary']['plays'] if p.get('text') == 'Start game' and p.get('period', {}).get('number') == 1 and p.get('clock', {}).get('displayValue') == '20:00' and p.get('wallclock')]
assert len(starts) == 1
t = lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
assert all(t(s) < t(starts[0]) for s in (row['ask_observed_at'], row['model_observed_at'], '2026-12-02T05:10:53+00:00'))
print('No-score reason, frozen inputs and recorded timing reconciled; external receipts and market identity are not independently authenticated.')

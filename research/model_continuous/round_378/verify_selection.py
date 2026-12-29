#!/usr/bin/env python3
"""Reconcile the frozen cohort, prior score, status gate and terminal rejection."""
import csv, gzip, hashlib, json, sys
from pathlib import Path
root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous'
sys.path.insert(0, str(base/'round_376'))
from select_new_finals import select_new_finals
freeze = base/'freeze_2026-12-02/freeze.csv'
gate = json.loads(Path(__file__).with_name('gate.json').read_text())
receipt = json.loads(Path(__file__).with_name('settlement_check.json').read_text())
assert hashlib.sha256(freeze.read_bytes()).hexdigest() == gate['freeze_sha256'] == receipt['freeze_sha256']
with freeze.open(newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['status']=='INCLUDED' and r['ask']]
with gzip.open(base/'round_372/delta.json.gz','rt') as f:
    prior = {r['game_id'] for r in json.load(f)['scores']}
new = select_new_finals([r['game_id'] for r in rows],gate['statuses'],prior)
assert prior == {'401912233'} and new == ['401918989']
assert receipt['gate_checked_at_utc'] == gate['checked_at_utc']
row = next(r for r in rows if r['game_id'] == new[0])
market = receipt['market']
assert market['ticker'] == row['ticker']
assert receipt['espn_status']['completed'] and receipt['espn_status']['state']=='post'
assert market['status']=='active' and market['result']=='' and market['settlement_value'] is None and market['settlement_ts'] is None
assert receipt['checks']==[{'game_id':new[0],'reason':'market_not_terminal_binary'}] and receipt['scores']==[]
print('One unscored final selected; saved Kalshi receipt is active and has no binary result. No score.')

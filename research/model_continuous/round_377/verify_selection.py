#!/usr/bin/env python3
"""Reconcile the saved gate with the last scored December 2 game, offline."""
import csv
import gzip
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'research/model_continuous/round_376'))
from select_new_finals import select_new_finals

base = root / 'research/model_continuous'
with (base / 'freeze_2026-12-02/freeze.csv').open(newline='') as f:
    priced = [r['game_id'] for r in csv.DictReader(f) if r['status'] == 'INCLUDED' and r['ask']]
with gzip.open(base / 'round_372/delta.json.gz', 'rt') as f:
    prior = {r['game_id'] for r in json.load(f)['scores']}
gate = json.loads(Path(__file__).with_name('gate.json').read_text())
assert prior == {'401912233'}
assert select_new_finals(priced, gate['statuses'], prior) == []
print('One saved December 2 prior score; no newly final priced game in this receipt.')

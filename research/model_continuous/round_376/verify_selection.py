"""Reconcile the saved gate and last known December 2 score, without network access."""
import csv
import gzip
import json
from pathlib import Path
from select_new_finals import select_new_finals

root = Path(__file__).resolve().parents[3]
with (root / 'research/model_continuous/freeze_2026-12-02/freeze.csv').open(newline='') as f:
    priced = [r['game_id'] for r in csv.DictReader(f) if r['status'] == 'INCLUDED' and r['ask']]
gate = json.loads(Path(__file__).with_name('gate.json').read_text())
with gzip.open(root / 'research/model_continuous/round_372/delta.json.gz', 'rt') as f:
    scored = {r['game_id'] for r in json.load(f)['scores']}
assert scored == {'401912233'}
new = select_new_finals(priced, gate['statuses'], scored)
assert new == []
print('One saved December 2 prior score; no newly final priced game in the gate receipt.')

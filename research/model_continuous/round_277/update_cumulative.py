#!/usr/bin/env python3
"""Upsert only verified new frozen scores into the existing cumulative file."""
import gzip
import json
import os
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[3]
base = Path(__file__).resolve().parent
cumulative = root/'research/model_continuous/freeze_cumulative/score.json'
old_path = base/'previous_cumulative.json'
with gzip.open(base/'delta.json.gz','rt') as f: delta = json.load(f)
verification = json.loads((base/'delta_verification.json').read_text())
assert verification['verified'] and verification['new_priced'] > 0
old = json.loads(old_path.read_text())
c = json.loads(cumulative.read_text())
old_rows = old['priced_rows'] + old['unpriced_rows']
old_scores = {r['game_id']:r for r in old_rows}
assert len(old_rows) == len(old_scores)
current = {r['game_id']:r for k in ('priced_rows','unpriced_rows') for r in c[k]}
assert current == old_scores, 'cumulative changed since previous round: reconcile before writing'
new = delta['delta']
assert len(new) == len({r['game_id'] for r in new})
assert not set(old_scores) & {r['game_id'] for r in new}
all_scores = old_rows + new
c.update(as_of_utc=delta['checked_at_utc'], source='research/model_continuous/round_277/delta.json.gz', priced_rows=[r for r in all_scores if 'ask' in r], unpriced_rows=[r for r in all_scores if 'ask' not in r], metrics=delta['metrics'])
with tempfile.NamedTemporaryFile(mode='w', dir=cumulative.parent, prefix='.score-round277-', delete=False) as f:
    path = Path(f.name)
    json.dump(c,f,indent=2,allow_nan=False)
    f.write('\n')
os.replace(path,cumulative)
print('Updated cumulative:',len(c['priced_rows']),'priced and',len(c['unpriced_rows']),'unpriced games')

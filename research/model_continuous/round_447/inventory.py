#!/usr/bin/env python3
"""Inventory market/schema only; deliberately do not score saved outcomes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

root = Path(__file__).resolve().parents[3]
source = root / 'research/live_game/results/paper_log_historical_nba_gamelines.jsonl'
h = sha256()
markets = Counter()
keys = Counter()
states = Counter()
rows = 0
with source.open('rb') as f:
    for raw in f:
        h.update(raw)
        row = json.loads(raw)
        rows += 1
        markets[str(row.get('market', '<missing>'))] += 1
        keys.update(row.keys())
        state = row.get('game_state')
        if isinstance(state, dict):
            states.update(state.keys())
        elif state is not None:
            states['<non-dict>'] += 1
result = {'source': str(source.relative_to(root)), 'sha256': h.hexdigest(),
          'rows': rows, 'markets': dict(sorted(markets.items())),
          'top_level_key_counts': dict(sorted(keys.items())),
          'game_state_key_counts': dict(sorted(states.items())),
          'outcomes_scored': 0}
out = Path(__file__).with_name('inventory.json')
out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))

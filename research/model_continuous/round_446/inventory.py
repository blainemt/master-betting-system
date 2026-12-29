#!/usr/bin/env python3
"""Inventory saved quote observations without reading settlement records."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
source = root / 'research/paper_trading/exp1_round_1/captured_scan.jsonl'
raw = source.read_bytes()
types = Counter()
candidate_keys = set()
snapshot_keys = set()
counts = Counter()

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

for line in raw.splitlines():
    # Parsing records does not use outcome values; non-snapshot records are ignored.
    record = json.loads(line)
    kind = record.get('event_type', '<missing>')
    types[kind] += 1
    if kind != 'screened_snapshot':
        continue
    counts['screened'] += 1
    c = record['candidate']
    candidate_keys.update(c)
    snapshot_keys.update(record)
    counts['yes'] += c.get('side') == 'yes'
    counts['prop_yes'] += c.get('side') == 'yes' and str(c.get('market', '')).startswith('PROP:')
    counts['ask_present'] += c.get('ask') is not None
    counts['captured_before_start'] += dt(c['captured_at']) < dt(c['start_utc'])
    counts['decision_at_or_after_start'] += dt(record['decision_at']) >= dt(c['start_utc'])
    counts['own_probability_present'] += record.get('own_certified_probability') is not None
    counts['clock_key_present'] += any(k.lower() in {'clock', 'game_clock', 'period', 'quarter'} for k in c)
    counts['current_stat_key_present'] += any(k.lower() in {'cur_stat', 'current_stat', 'current_count'} for k in c)

assert sha256(source.read_bytes()).digest() == sha256(raw).digest(), 'source changed'
result = {'source': str(source.relative_to(root)), 'sha256': sha256(raw).hexdigest(),
          'event_types': dict(types), 'snapshot_counts': dict(counts),
          'candidate_keys': sorted(candidate_keys), 'snapshot_keys': sorted(snapshot_keys),
          'new_clock_snapshots_scored': 0, 'new_clock_games_scored': 0,
          'new_timed_live_asks_scored': 0}
Path(__file__).with_name('inventory.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))

#!/usr/bin/env python3
"""Inventory saved November 2 candidate fields only; never open settlements."""
import collections
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
source = root / 'research/live_snipe/nov2/live/live_cands.json'
rows = json.loads(source.read_text())
counts = collections.Counter(k for row in rows for k in row)
time_keys = {'timestamp', 'scan_ts', 'quote_ts', 'model_ts', 'observed_at', 'captured_at'}
pmf_keys = {'pregame_pmf', 'pre_pmf', 'pregame_probability', 'model_p_pre'}
result = {
    'source': str(source.relative_to(root)),
    'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'rows': len(rows),
    'distinct_game_labels': len({row.get('game') for row in rows}),
    'distinct_tickers': len({row.get('ticker') for row in rows}),
    'field_counts': dict(sorted(counts.items())),
    'start_utc_values': dict(sorted(collections.Counter(row.get('start_utc') for row in rows).items())),
    'rows_with_period': sum('period' in row for row in rows),
    'rows_with_clock': sum('clock' in row for row in rows),
    'rows_with_inspected_time_key': sum(bool(time_keys.intersection(row)) for row in rows),
    'rows_with_inspected_pregame_key': sum(bool(pmf_keys.intersection(row)) for row in rows),
}
Path(__file__).with_name('candidate_inventory.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))

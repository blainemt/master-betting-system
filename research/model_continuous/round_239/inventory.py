#!/usr/bin/env python3
"""Structural inventory only; never reads results or settlements."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_name('inventory.json')
FILES = [ROOT / 'research/live_snipe/nov3' / f'chosen_{label}_live.json' for label in ('LARGE', 'STRETCH', 'SMALL')]

def keys_deep(value):
    result = set()
    if isinstance(value, dict):
        for k, v in value.items():
            result.add(k)
            result.update(keys_deep(v))
    elif isinstance(value, list):
        for v in value:
            result.update(keys_deep(v))
    return result

items = []
all_tickers = set()
for path in FILES:
    raw = path.read_bytes()
    data = json.loads(raw)
    rows = data['legs']
    assert all(isinstance(r, dict) and 'ticker' in r for r in rows)
    all_tickers.update(r['ticker'] for r in rows)
    deep = set().union(*(keys_deep(r) for r in rows))
    items.append({
        'path': str(path.relative_to(ROOT)), 'sha256': hashlib.sha256(raw).hexdigest(),
        'rows': len(rows), 'distinct_tickers': len({r['ticker'] for r in rows}),
        'root_keys': sorted(data), 'recursive_row_keys': sorted(deep),
        'captured_at_nonnull': sum(r.get('captured_at') is not None for r in rows),
        'ask_now_nonnull': sum(r.get('ask_now') is not None for r in rows),
    })
result = {'files': items, 'row_occurrences': sum(x['rows'] for x in items), 'distinct_tickers': len(all_tickers)}
OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))

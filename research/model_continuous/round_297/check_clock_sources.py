#!/usr/bin/env python3
"""Inspect saved candidate field names only; do not grade outcomes or call APIs."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sources = [
    ('research/live_snipe/dec01_hp/pool.json', 'legs'),
    ('research/live_snipe/dec01_today/pool.json', None),
]
out = []
for path, member in sources:
    raw = (root / path).read_bytes()
    obj = json.loads(raw)
    rows = obj[member] if member else obj
    assert isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
    keys = sorted({key for row in rows for key in row})
    required_state_keys = {'clock', 'period', 'cur_stat'}
    n_complete_state = sum(required_state_keys <= row.keys() for row in rows)
    out.append({'source':path, 'sha256':hashlib.sha256(raw).hexdigest(),
                'rows':len(rows), 'row_keys':keys,
                'rows_with_clock_period_cur_stat':n_complete_state})
result = {'sources':out, 'meaning':'Fields only; no outcomes were scored. A zero is not proof about other sources or differently named fields.'}
print(json.dumps(result, indent=2, sort_keys=True))

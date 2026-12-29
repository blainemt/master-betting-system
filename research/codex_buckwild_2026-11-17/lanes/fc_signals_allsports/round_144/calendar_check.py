#!/usr/bin/env python3
"""Pre-outcome, deterministic audit of R139's fixed PT validation dates."""
from datetime import date, timedelta
import json
from pathlib import Path
import hashlib

here = Path(__file__).resolve().parent
original = here.parent / 'round_139' / 'PREREG.md'
raw = original.read_bytes()
text = raw.decode('utf-8')
statements = [
    'validation Dec 10–17 PT',
    'Require >=30 distinct settled games over >=10 PT dates in validation',
]
for statement in statements:
    if statement not in text:
        raise SystemExit(f'Original prereg did not contain required text: {statement!r}')
start, end = date(2026, 12, 10), date(2026, 12, 17)
days = []
d = start
while d <= end:
    days.append(d.isoformat())
    d += timedelta(days=1)
independent_count = (end - start).days + 1
assert len(days) == independent_count == 8
assert len(set(days)) == len(days)
result = {
    'r139_prereg_sha256': hashlib.sha256(raw).hexdigest(),
    'verified_text': statements,
    'validation_dates_pt': days,
    'enumerated_count': len(days),
    'difference_plus_one_count': independent_count,
    'minimum_dates': 10,
    'maximum_possible_shortfall': 10 - len(days),
    'economic_tests_scored': 0,
    'target_outcome_accessed': False,
}
(here / 'calendar_check.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))

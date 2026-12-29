#!/usr/bin/env python3
"""Derive middle-hit breakeven from the existing R137 pregame screen only."""
import hashlib, json, statistics
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path

base = Path(__file__).resolve().parent
src = base.parent / 'round_137' / '2026-12-01.screen.json'
raw = src.read_bytes()
data = json.loads(raw)
assert data['outcomes_accessed'] is False
rows = data['pairs']
assert len(rows) == 286
stats = defaultdict(list)
for row in rows:
    assert row['direction'] == 'increasing'
    a, b = D(str(row['ask_yes'])), D(str(row['ask_no']))
    assert D(0) < a < D(1) and D(0) < b < D(1)
    fee = lambda p: D('.07') * p * (D(1) - p)
    cost = a + b + fee(a) + fee(b)
    aa, bb = min(a + D('.01'), D('.99')), min(b + D('.01'), D('.99'))
    stress = aa + bb + fee(aa) + fee(bb)
    assert abs((D(1) - cost) - D(str(row['margin']))) < D('0.000000001')
    assert abs((D(1) - stress) - D(str(row['stress_margin']))) < D('0.000000001')
    stats[row['family']].append((float(cost-D(1)), float(stress-D(1)), row['game_id']))
result = {'source':str(src.relative_to(base.parent.parent.parent)), 'source_sha256':hashlib.sha256(raw).hexdigest(), 'formula':'E[profit] = middle_probability - (cost - 1)', 'family':{}}
for family, vals in sorted(stats.items()):
    x=[v[0] for v in vals]; s=[v[1] for v in vals]; gs={v[2] for v in vals}
    result['family'][family]={'pairs':len(vals),'games':len(gs),'base_hurdle_min':min(x),'base_hurdle_median':statistics.median(x),'base_hurdle_mean':statistics.mean(x),'base_hurdle_max':max(x),'stress_hurdle_min':min(s),'stress_hurdle_median':statistics.median(s),'stress_hurdle_mean':statistics.mean(s),'stress_hurdle_max':max(s),'nonpositive_base':sum(v<=0 for v in x),'base_above_one':sum(v>1 for v in x),'stress_above_one':sum(v>1 for v in s)}
(base/'hurdle_results.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
print(json.dumps(result, indent=2, sort_keys=True))

#!/usr/bin/env python3
"""Compare two existing identity predicates on pre-registered rule mutations."""
import hashlib
import importlib.util
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
here = Path(__file__).resolve().parent
source = root / 'research/model_continuous/round_353/identity_results.json'
guard_path = root / 'research/model_continuous/round_365/identity_guard.py'
grader_path = root / 'research/model_continuous/cbb_identity_grader.py'

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

grader, guard = load('grader370', grader_path), load('guard370', guard_path)
cases = json.loads(source.read_text())['cases']
assert len(cases) == 5
records = []
for c in cases:
    row, home, away, market = c['row'], c['home_team'], c['away_team'], c['market']
    for variant, m in [('original', market), ('contradiction', dict(market, rules_primary=market['rules_primary'] + ' However, this market always resolves to No.'))]:
        records.append({'game_id': row['game_id'], 'variant': variant,
                        'shared_reason': grader.market_identity_reason(row, home, away, m),
                        'strict_reason': guard.identity_reason(row, home, away, m)})
result = {'sha256': {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (source, grader_path, guard_path)}, 'records': records}
(here / 'rule_results.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))

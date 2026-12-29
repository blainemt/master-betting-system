#!/usr/bin/env python3
"""Synthetic fixture only. No real outcomes or network requests."""
import copy
import importlib.util
import json
from pathlib import Path
import safe_batch

base = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('fixture_371', base / 'round_371/test_paper_batch.py')
fixture_mod = importlib.util.module_from_spec(spec)
# The fixture imports its sibling module.
import sys
sys.path.insert(0, str(base / 'round_371'))
spec.loader.exec_module(fixture_mod)

cases = [('clean', None, None, True)]
for field in ('model_p', 'model_p_raw', 'ask'):
    for value in ('nan', 'inf', '-inf', 'bad', '0', '1'):
        cases.append((field + '=' + value, field, value, False))
for field in ('model_p', 'model_p_raw', 'ask'):
    cases.append((field + '=boolean_true', field, True, False))
for field in ('model_p_capped', 'model_p_saturated'):
    for value in ('true', 'unknown', '2'):
        cases.append((field + '=' + value, field, value, False))
    for value in ('false', '0'):
        cases.append((field + '=' + value, field, value, True))

results = []
for name, field, value, should_score in cases:
    item = fixture_mod.fixture()
    if field:
        item['row'][field] = value
    def run(fn):
        try:
            r = fn([copy.deepcopy(item)])
            return {'scored': bool(r['scores']), 'reason': r['decisions'][0]['reason']}
        except Exception as e:
            return {'scored': False, 'reason': 'EXCEPTION:' + type(e).__name__}
    old, new = run(safe_batch.batch.grade_batch), run(safe_batch.grade_batch)
    assert new['scored'] == should_score, (name, old, new)
    assert not new['reason'].startswith('EXCEPTION:')
    results.append({'case': name, 'expected_scored': should_score, 'old': old, 'wrapper': new})

x = fixture_mod.fixture()
try:
    safe_batch.grade_batch([x, copy.deepcopy(x)])
except ValueError:
    duplicate_rejected = True
else:
    duplicate_rejected = False
assert duplicate_rejected
y = fixture_mod.fixture()
y['row']['game_id'] = 'synthetic-other'
y['row']['model_p_saturated'] = 'unknown'
mixed = safe_batch.grade_batch([x, y])
assert len(mixed['scores']) == 1
assert [d['reason'] for d in mixed['decisions']] == ['priced', 'true_or_ambiguous_probability_flag']
output = {'fixture_cases': len(results), 'expected_scored': sum(r['expected_scored'] for r in results),
          'expected_rejected': sum(not r['expected_scored'] for r in results),
          'old_unexpected_scored': [r['case'] for r in results if r['old']['scored'] and not r['expected_scored']],
          'old_exceptions': [r['case'] for r in results if r['old']['reason'].startswith('EXCEPTION:')],
          'wrapper_all_expected': True, 'duplicate_batch_rejected': duplicate_rejected,
          'mixed_batch_valid_and_rejection_separated': True, 'cases': results}
Path(__file__).with_name('input_results.json').write_text(json.dumps(output, indent=2)+'\n')
print(json.dumps({k:v for k,v in output.items() if k != 'cases'}, indent=2))

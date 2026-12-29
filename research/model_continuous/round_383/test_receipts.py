#!/usr/bin/env python3
"""Fabricated paper-scorer receipts; no network or real outcomes."""
import copy
import importlib.util
import json
import sys
from pathlib import Path
import receipt_guard

base = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base / 'round_371'))
spec = importlib.util.spec_from_file_location('fixture_371', base / 'round_371/test_paper_batch.py')
fixture_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture_mod)


def fixture():
    item = fixture_mod.fixture()
    item['receipt_times'] = {'summary_observed_at': '2026-12-03T01:59:00Z',
                             'market_observed_at': '2026-12-03T02:01:00Z'}
    return item


def set_value(item, path, value):
    obj = item
    for key in path[:-1]:
        obj = obj[key]
    if value is None:
        obj.pop(path[-1], None)
    else:
        obj[path[-1]] = value

cases = [
    ('valid', None, None, '2026-12-03T02:05:00Z', 'priced'),
    ('settlement_equals_receipt', ('receipt_times','market_observed_at'), '2026-12-03T02:00:00Z', '2026-12-03T02:05:00Z', 'priced'),
    ('receipt_equals_evaluation', ('receipt_times','market_observed_at'), '2026-12-03T02:05:00Z', '2026-12-03T02:05:00Z', 'priced'),
    ('equivalent_offset', ('receipt_times','market_observed_at'), '2026-12-02T18:01:00-08:00', '2026-12-03T02:05:00Z', 'priced'),
    ('missing_summary_receipt', ('receipt_times','summary_observed_at'), None, '2026-12-03T02:05:00Z', 'invalid_receipt_chronology'),
    ('missing_market_receipt', ('receipt_times','market_observed_at'), None, '2026-12-03T02:05:00Z', 'invalid_receipt_chronology'),
    ('naive_summary', ('receipt_times','summary_observed_at'), '2026-12-03T01:59:00', '2026-12-03T02:05:00Z', 'invalid_receipt_chronology'),
    ('invalid_market', ('receipt_times','market_observed_at'), 'bad', '2026-12-03T02:05:00Z', 'invalid_receipt_chronology'),
    ('nonstring_market', ('receipt_times','market_observed_at'), True, '2026-12-03T02:05:00Z', 'invalid_receipt_chronology'),
    ('naive_evaluation', None, None, '2026-12-03T02:05:00', 'invalid_receipt_chronology'),
    ('summary_equals_start', ('receipt_times','summary_observed_at'), '2026-12-02T23:31:00Z', '2026-12-03T02:05:00Z', 'receipt_not_after_start'),
    ('summary_before_start', ('receipt_times','summary_observed_at'), '2026-12-02T23:30:59Z', '2026-12-03T02:05:00Z', 'receipt_not_after_start'),
    ('market_equals_start', ('receipt_times','market_observed_at'), '2026-12-02T23:31:00Z', '2026-12-03T02:05:00Z', 'receipt_not_after_start'),
    ('settlement_after_receipt', ('receipt_times','market_observed_at'), '2026-12-03T01:59:59Z', '2026-12-03T02:05:00Z', 'settlement_outside_receipt_window'),
    ('summary_after_evaluation', ('receipt_times','summary_observed_at'), '2026-12-03T02:05:01Z', '2026-12-03T02:05:00Z', 'receipt_after_evaluation'),
    ('market_after_evaluation', ('receipt_times','market_observed_at'), '2026-12-03T02:05:01Z', '2026-12-03T02:05:00Z', 'receipt_after_evaluation'),
    ('settlement_at_start', ('market','settlement_ts'), '2026-12-02T23:31:00Z', '2026-12-03T02:05:00Z', 'settlement_time_unverified'),
]
results = []
for name, path, value, evaluated, expected in cases:
    item = fixture()
    if path:
        set_value(item, path, value)
    old = receipt_guard.safe_batch.grade_batch([copy.deepcopy(item)])
    new = receipt_guard.grade_batch([copy.deepcopy(item)], evaluated)
    reason = new['decisions'][0]['reason']
    assert reason == expected, (name, reason, expected)
    assert len(new['scores']) == int(expected == 'priced'), (name, new)
    results.append({'case': name, 'expected': expected, 'old': old['decisions'][0]['reason'],
                    'old_scored': bool(old['scores']), 'new': reason, 'new_scored': bool(new['scores'])})
# A pre-existing rejection remains a rejection; duplicate IDs must still fail.
item = fixture(); item['row']['model_p_saturated'] = 'unknown'
assert receipt_guard.grade_batch([item], '2026-12-03T02:05:00Z')['decisions'][0]['reason'] == 'true_or_ambiguous_probability_flag'
try:
    receipt_guard.grade_batch([fixture(), fixture()], '2026-12-03T02:05:00Z')
except ValueError:
    pass
else:
    raise AssertionError('duplicate game IDs accepted')
output = {'fixture_count': len(results), 'expected_valid': sum(r['expected'] == 'priced' for r in results),
          'old_scored_new_rejected': [r['case'] for r in results if r['old_scored'] and not r['new_scored']],
          'new_all_expected': True, 'existing_flag_rejection_preserved': True,
          'duplicate_batch_rejected': True, 'cases': results}
Path(__file__).with_name('receipt_results.json').write_text(json.dumps(output, indent=2)+'\n')
print(json.dumps({k:v for k,v in output.items() if k != 'cases'}, indent=2))

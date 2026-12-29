#!/usr/bin/env python3
"""Fabricated-input check of R137 score(), no network and no cohort/outcome reads."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
source = Path(__file__).resolve().parent.parent / 'round_137' / 'grade_after_settlement.py'
spec = importlib.util.spec_from_file_location('r137_grader', source)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

pair = {'easy_yes': 'LOW', 'hard_no': 'HIGH', 'family': 'KXNBATOTAL',
        'game_id': 'FAKE_GAME', 'ask_yes': .48, 'ask_no': .48}
markets = {'LOW': {'ticker': 'LOW', 'status': 'settled', 'result': 'yes'},
           'HIGH': {'ticker': 'HIGH', 'status': 'settled', 'result': 'no'}}

def additional_identity_guard(p, m):
    """Only ticker binding and distinctness, not event/rules/finality verification."""
    first, second = p['easy_yes'], p['hard_no']
    if not isinstance(first, str) or not isinstance(second, str) or first == second:
        return False
    return all(isinstance(m.get(t), dict) and m[t].get('ticker') == t for t in (first, second))

def run(p, m):
    result = old.score([p], m)
    return {'old_binary_pairs': result['counts'].get('binary_pairs', 0),
            'old_counts': result['counts'], 'identity_guard': additional_identity_guard(p, m)}

cases = {'valid_fabricated': (copy.deepcopy(pair), copy.deepcopy(markets))}
p, m = copy.deepcopy(pair), copy.deepcopy(markets)
m['LOW']['ticker'] = 'WRONG'
cases['response_ticker_mismatch'] = p, m
p, m = copy.deepcopy(pair), copy.deepcopy(markets)
p['hard_no'] = 'LOW'
cases['same_ticker_both_legs'] = p, m
p, m = copy.deepcopy(pair), copy.deepcopy(markets)
m['HIGH']['result'] = 'scalar'
cases['nonbinary'] = p, m
p, m = copy.deepcopy(pair), copy.deepcopy(markets)
m['HIGH']['status'] = 'open'
cases['unsettled'] = p, m
p, m = copy.deepcopy(pair), copy.deepcopy(markets)
m['LOW']['result'], m['HIGH']['result'] = 'no', 'yes'
cases['nesting_violation'] = p, m
result = {name: run(p, m) for name, (p, m) in cases.items()}
assert result['valid_fabricated']['old_binary_pairs'] == 1 and result['valid_fabricated']['identity_guard']
for name in ('response_ticker_mismatch', 'same_ticker_both_legs'):
    assert result[name]['old_binary_pairs'] == 1 and not result[name]['identity_guard']
for name in ('nonbinary', 'unsettled', 'nesting_violation'):
    assert result[name]['old_binary_pairs'] == 0 and result[name]['old_counts'][{'nonbinary':'nonbinary_or_void','unsettled':'unsettled','nesting_violation':'nesting_violation'}[name]] == 1
print(json.dumps(result, indent=2, sort_keys=True))

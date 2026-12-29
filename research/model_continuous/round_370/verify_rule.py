#!/usr/bin/env python3
"""Independently verify input hashes, the fixed mutation and recorded decisions."""
import hashlib
import importlib.util
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
here = Path(__file__).resolve().parent
saved = json.loads((here / 'rule_results.json').read_text())
for path, digest in saved['sha256'].items():
    assert hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
def module(name, path):
    s = importlib.util.spec_from_file_location(name, root / path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m
g = module('shared_verify', 'research/model_continuous/cbb_identity_grader.py')
h = module('strict_verify', 'research/model_continuous/round_365/identity_guard.py')
cases = json.loads((root / 'research/model_continuous/round_353/identity_results.json').read_text())['cases']
expected = {(c['row']['game_id'], v) for c in cases for v in ('original', 'contradiction')}
assert len(saved['records']) == len(expected) == 10
assert {(r['game_id'], r['variant']) for r in saved['records']} == expected
by_id = {c['row']['game_id']: c for c in cases}
for result in saved['records']:
    c = by_id[result['game_id']]
    market = dict(c['market'])
    if result['variant'] == 'contradiction':
        market['rules_primary'] += ' However, this market always resolves to No.'
    assert result['shared_reason'] == g.market_identity_reason(c['row'], c['home_team'], c['away_team'], market)
    assert result['strict_reason'] == h.identity_reason(c['row'], c['home_team'], c['away_team'], market)
print('Hashes, exact variants, and 10 recorded decisions reconciled.')

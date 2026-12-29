#!/usr/bin/env python3
"""Reconcile saved identity-only output with original frozen receipts."""
import hashlib
import json
from pathlib import Path

p = Path(__file__).resolve().parent
root = p.parents[2]
r = json.loads((p/'identity_results.json').read_text())
src = (root/r['source']).read_bytes()
assert hashlib.sha256(src).hexdigest() == r['source_sha256']
assert hashlib.sha256((root/'research/model_continuous/round_351/identity_guard.py').read_bytes()).hexdigest() == r['guard_sha256']
d = json.loads(src)
assert r['source_checked_at_utc'] == d['checked_at_utc']
a = d['dec2_identity_dry_run']
assert len(r['cases']) == len(a) == r['count'] == 5
for case, saved in zip(r['cases'], a):
    assert case['row'] == {k:saved['row'][k] for k in ('game_id','home','away','ticker','tip_pt')}
    assert case['home_team'] == saved['espn_teams']['home']
    assert case['away_team'] == saved['espn_teams']['away']
    assert case['market'] == {k:saved['market'][k] for k in ('ticker','yes_sub_title','rules_primary')}
    assert case['team_identity_reason'] == saved['identity_reason']
    assert case['original_market_reason'] == saved['market_identity_reason']
    assert case['candidate_reason'] == 'unverified_complete_matchup'
    assert case['opposing_ticker_reason'] == 'market_ticker_mismatch'
    assert case['next_day_reason'] == 'event_ticker_mismatch'
    assert "men's college basketball game originally scheduled" in case['market']['rules_primary']
assert sum(c['team_identity_reason'] is None for c in r['cases']) == r['team_identity_accepted'] == 5
assert sum(c['original_market_reason'] is None for c in r['cases']) == r['original_market_accepted'] == 5
assert sum(c['candidate_reason'] is None for c in r['cases']) == r['candidate_accepted'] == 0
assert sum(c[k] is not None for c in r['cases'] for k in ('opposing_ticker_reason','next_day_reason')) == r['mutation_rejected'] == r['mutations'] == 10
print('Verified five saved cases, input fingerprints, original results, guard rejections, and ten mutation reasons.')

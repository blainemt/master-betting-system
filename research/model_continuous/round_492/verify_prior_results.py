#!/usr/bin/env python3
"""Check published aggregates and source hashes only; never open raw legs or outcomes."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
lab = root / 'research/strategy_lab'
listed = {}
for line in (lab / 'exp230_SHA256.txt').read_text().splitlines():
    if line and not line.startswith('#'):
        digest, name = line.split(maxsplit=1)
        if name.startswith('exp230_data/'):
            continue
        path = lab / name
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        assert actual == digest, name
        listed[name] = actual

result = json.loads((lab / 'exp230_fade_holdout_results.json').read_text())
p = result['primary_band_74_82']
f, flat, difference = p['FADED'], p['FLAT'], p['FADED_minus_FLAT']
assert (f['n'], f['n_games'], f['n_days'], f['e_ask_c'], f['e_ask_c_DATE_cluster']) == (156, 156, 29, 1.77, [-4.4, 7.83])
assert (flat['n'], flat['n_games'], flat['n_days'], flat['e_ask_c']) == (383, 383, 31, -2.82)
assert (difference['diff_c'], difference['CI95_date_c']) == (4.59, [-2.9, 11.27])
assert result['V303a_by_league']['nhl']['n_faded_games'] == 9
assert result['league_sign_check_nba_nhl']['nhl'] is None
assert result['VERDICT'].startswith('NOT PASSED')
assert round(f['e_ask_c'] - flat['e_ask_c'], 2) == difference['diff_c']
refresh = root / 'research/model_continuous/reliability_2026-11-29/2026-12-09_REFRESH.md'
assert refresh.is_file()
out = {'verification': 'published hashes and aggregate arithmetic checked; raw outcomes not opened',
       'prior_primary_faded_n': f['n'], 'prior_primary_flat_n': flat['n'],
       'prior_primary_faded_minus_flat_cents': difference['diff_c'],
       'prior_date_ci_cents': difference['CI95_date_c'],
       'prior_nhl_faded_games': 9,
       'round_new_scores': 0, 'source_sha256': listed,
       'daily_refresh_sha256': hashlib.sha256(refresh.read_bytes()).hexdigest()}
(root / 'research/model_continuous/round_492/verification.json').write_text(json.dumps(out, indent=2) + '\n')
print(json.dumps(out, indent=2))

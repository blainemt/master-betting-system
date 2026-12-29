#!/usr/bin/env python3
"""In-memory, synthetic-only tests of the existing Firecrawl mapper; no IO to databases."""
import csv
import importlib
import json
import sqlite3
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(root / 'research/firecrawl_sources'))
mapper = importlib.import_module('collect_consensus')
tip = '2026-11-15T23:00:00Z'
A = ('nba:fixture:bos-nyk', 'nba', 'BOS', 'NYK', tip)
B = ('nba:fixture:chi-phi', 'nba', 'CHI', 'PHI', tip)
E = ('nba:fixture:bos-phi', 'nba', 'BOS', 'PHI', tip)

def run(rows):
    con = sqlite3.connect(':memory:')
    con.execute('create table schedule(game_key text, sport text, away text, home text, tip_time text)')
    con.executemany('insert into schedule values(?,?,?,?,?)', rows)
    result = mapper.map_game(con, 'nba', tip, 'BOS', 'PHI')
    con.close()
    return result[0]

out = {'synthetic_only': True,
       'control_exact_two_team_match': run([A, E]),
       'unmatched_opponent': run([A]),
       'ambiguous_ab': run([A, B]),
       'ambiguous_ba': run([B, A])}
out['unmatched_returned_wrong_existing_key'] = out['unmatched_opponent'] == A[0]
out['ambiguous_depends_on_insertion_order'] = out['ambiguous_ab'] != out['ambiguous_ba']
assert out['control_exact_two_team_match'] == E[0]
with (root / 'research/codex_buckwild_2026-11-17/lanes/fc_signals_nba/round_139/coverage_daily.csv').open(newline='') as f:
    daily = list(csv.DictReader(f))
with (root / 'research/codex_buckwild_2026-11-17/lanes/fc_signals_nba/round_139/coverage.json').open() as f:
    prior = json.load(f)
checks = {}
for window in ('discovery', 'validation'):
    selected = [r for r in daily if r['window'] == window and r['table'] == 'consensus' and r['lead_min'] == '30']
    expected = prior['windows'][window]['tables']['consensus']['leads']['30']
    keys = ('total', 'flag', 'qualified')
    sums = {k: sum(int(r[k]) for r in selected) for k in keys}
    assert all(sums[k] == expected[k] for k in keys)
    checks[window] = {'days': len(selected), **sums}
out['prior_coverage_arithmetic'] = checks
print(json.dumps(out, indent=2, sort_keys=True))

#!/usr/bin/env python3
"""Independently compare all included candidate keys with previous cohorts."""
import collections
import datetime as dt
import gzip
import json
from pathlib import Path

root = Path('research/model_continuous')
out = root / 'round_69'
schedule = json.loads((out / 'schedule_check.json').read_text())
assert all('error' not in league for league in schedule['rows'])
finals = {str(event['id']) for league in schedule['rows'] for event in league['started'] if event['completed']}
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz', 'rt') as f:
    paper = json.load(f)
selected = [r for r in paper['candidates_included'] if str(r['event_id']) in finals]
keys = {(r['ticker'], r['side']) for r in selected}
assert len(keys) == len(selected)
prior = set()
for rd in range(27, 69):
    for path in (root / f'round_{rd}').glob('results*.json'):
        for row in json.loads(path.read_text()).get('cohort', []):
            key = (row['ticker'], row['side'])
            assert key not in prior
            prior.add(key)
new = keys - prior
results = json.loads((out / 'results.json').read_text())
assert len(new) == results['source_candidate_sides'] == 0
assert len(results['cohort']) == 0
summary = {'verified_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'final_game_candidate_sides': len(keys), 'final_game_candidate_sides_in_prior': len(keys & prior), 'prior_unique_sides': len(prior), 'new_sides': len(new), 'candidate_sides_by_league': dict(collections.Counter(r['league'] for r in selected)), 'final_games_with_candidates': len({str(r['event_id']) for r in selected}), 'method': 'Independent set comparison of included candidate ticker-side keys in checked final games against prior saved cohorts; no market settlements requested.'}
(out / 'absence_verification.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))

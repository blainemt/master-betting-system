#!/usr/bin/env python3
"""Check the saved market audit against recorded ticket and paper sources; do not score outcomes."""
import collections
import gzip
import json
from pathlib import Path

root = Path('research/model_continuous/round_47')
audit = json.loads((root / 'source_audit.json').read_text())
settled = {r['ticker'] for r in audit['market_audit']['result_or_settled'] if r['ticker'].startswith('KXNFL')}
legs = []
for path in Path('data/real_bets').glob('*nov29_NFL*json'):
    data = json.loads(path.read_text())
    for row in data['legs']:
        if row.get('paper_model_p') is not None and row.get('ticker') in settled and '10:00 AM PT' in row.get('kickoff', ''):
            keys = [k for k in row if any(s in k.lower() for s in ('time', 'timestamp', 'observed', 'fetched'))]
            legs.append((row['ticker'], row['side'], keys))
assert len(settled) == len(legs) == len({(t, s) for t, s, _ in legs})
assert not any(keys for _, _, keys in legs)
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz', 'rt') as f:
    paper = json.load(f)
nhl = [r for r in paper['candidates_included'] if r.get('event_id') == '401892823']
result = {'settled_ticket_associated_nfl_untimed_unique_sides': len(legs), 'per_leg_observation_time_fields': 0, 'nhl_paper_candidate_sides': len(nhl), 'nhl_paper_unique_tickers': len({r['ticker'] for r in nhl}), 'nhl_quote_time_counts': dict(collections.Counter(r['source_fetched_at'] for r in nhl)), 'paper_freeze_pt': paper['frozen_at_pt']}
(root / 'coverage_verified.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))

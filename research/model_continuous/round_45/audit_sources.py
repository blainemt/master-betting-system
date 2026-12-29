#!/usr/bin/env python3
"""Audit possible final-game records without reading prior outcomes or scoring legs."""
import gzip
import json
from pathlib import Path

schedule = json.loads(Path('research/model_continuous/round_45/schedule_check.json').read_text())
finals = [e for row in schedule['rows'] for e in row.get('started', []) if e.get('completed')]
assert {e['id'] for e in finals} == {'401921415', '401923306', '401920776', '401929036'}
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz', 'rt') as f:
    candidates = json.load(f)
final_ids = {e['id'] for e in finals}
paper_matches = [x for x in candidates['candidates_included'] if str(x.get('event_id')) in final_ids]

# Only identify Nov 29 tickers or names in the preexisting real-bet records.
# Do not copy or report outcomes. Text match is a search, not proof of absence.
markers = ('RADFORD', 'LOWELL', 'NIAGARA', 'MERRIMACK', 'COLGATE', 'NEW HAVEN', 'MITCHELL MARINERS', 'RADUML', 'NIAGMAI', 'MERM', 'MRMK', 'MITNEW')
files = sorted(Path('data/real_bets').rglob('*.json')) + [Path('data/real_kalshi_combos.jsonl')]
hits = []
for path in files:
    try:
        s = path.read_text().upper()
    except (OSError, UnicodeError):
        continue
    # Match a single line to avoid attributing a different date to an old game.
    for line in s.splitlines():
        if ('26NOV29' in line or '2026-11-29' in line) and any(m in line for m in markers):
            hits.append(str(path)); break
result = {
    'schedule_final_games': finals,
    'paper_freeze_pt': candidates['frozen_at_pt'],
    'paper_included_matching_final_event_ids': len(paper_matches),
    'paper_unstarted_leagues': sorted({x['league'] for x in candidates['events_unstarted']}),
    'real_bet_json_and_combo_files_searched': len(files),
    'name_or_ticker_line_matches': hits,
    'search_limit': 'Same-line text search of specified markers, not a complete ticker mapping; other sources and untimed legs may exist.',
    'graded_file_mtime_utc': __import__('datetime').datetime.fromtimestamp(Path('research/strategy_lab/real_legs_graded.json').stat().st_mtime, __import__('datetime').timezone.utc).isoformat(),
    'exposed_comparisons_scored': 0,
    'held_out_comparisons_scored': 0,
}
Path('research/model_continuous/round_45/source_audit.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))

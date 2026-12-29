#!/usr/bin/env python3
"""Read-only audit of the specified local historical sources; no live DBs."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_name('clock_audit.json')
summary_dir = ROOT / 'data/nba_factors/summary_slim'
fields = Counter()
dates = []
for path in sorted(summary_dir.glob('*.json')):
    with path.open() as f:
        game = json.load(f)
    dates.append(game['date'])
    for play in game.get('plays', []):
        fields.update(play.keys())

snapshot = ROOT / 'research/live_snipe/c5/box_snapshot.json'
with snapshot.open() as f:
    c5 = json.load(f)
nba = c5['MEMPOR']
result = {
    'status': 'blocked_no_eligible_join',
    'n': 0, 'n_games': 0, 'n_ask': 0,
    'brier_clock_minus_ignore': None, 'log_loss_clock_minus_ignore': None,
    'brier_clock_minus_ask': None, 'log_loss_clock_minus_ask': None,
    'brier_ignore_minus_ask': None, 'log_loss_ignore_minus_ask': None,
    'game_clustered_bootstrap': None,
    'audit': {
        'nba_summary_files': len(dates),
        'nba_summary_earliest_start_utc': min(dates) if dates else None,
        'nba_summary_latest_start_utc': max(dates) if dates else None,
        'nba_play_fields': dict(sorted(fields.items())),
        'c5_nba_snapshot_fields': sorted(nba.keys()),
        'c5_nba_state': nba['state'],
        'c5_nba_game_in_summary_slim': (summary_dir / '401909895.json').exists(),
        'matchup_o2_pbp_files': sum(p.is_file() for p in (ROOT / 'data/raw/matchup_O2/pbp').iterdir()),
        'nhl_pbp_data_files': sum(p.is_file() and p.suffix != '.md' for p in (ROOT / 'data/raw/nhl_pbp').iterdir()),
    },
}
OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))

"""Audit training inputs without reading any 2026-27 results or settlements."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'audit_inputs.json'
COLS = ['game_id', 'season', 'week', 'season_type', 'player_id', 'team',
        'opponent_team', 'position_group', 'passing_yards', 'rushing_yards',
        'receiving_yards', 'receptions']


def main():
    schedule = pd.read_csv(ROOT / 'data/raw/nfl_games.csv',
                           usecols=['game_id', 'season', 'gameday', 'gametime'])
    schedule = schedule[schedule.season.between(2020, 2025)]
    files = []
    for year in range(2020, 2026):
        path = ROOT / f'data/raw/nfl_week_{year}.csv'
        frame = pd.read_csv(path, usecols=COLS, low_memory=False)
        games = frame[['game_id']].drop_duplicates().merge(schedule, on='game_id', how='left')
        item = {'path': str(path.relative_to(ROOT)), 'rows': len(frame),
                'games': len(games), 'games_without_schedule': int(games.gameday.isna().sum()),
                'games_without_start_time': int(games.gametime.isna().sum()),
                'earliest_game_date': str(games.gameday.min()),
                'latest_game_date': str(games.gameday.max()),
                'duplicate_player_game_rows': int(frame.duplicated(['game_id', 'player_id']).sum()),
                'non_null_stats': {c: int(frame[c].notna().sum()) for c in
                                   ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions']}}
        files.append(item)
    pbp = ROOT / 'data/raw/matchup_O2/pbp'
    data = {'nfl_weekly': files,
            'nfl_schedule': 'data/raw/nfl_games.csv (schedule columns only)',
            'nfl_conclusion': 'Prior player-game stat history exists; timestamp-safe use requires joining schedule and excluding prior games without known completion before tip.',
            'm_def': {'pbp_file_count': len([p for p in pbp.rglob('*') if p.is_file()]),
                      'lineup_files': 'data/raw/lineups contain forward-looking lineup snapshots, not established defender or position-on-court defensive rates',
                      'status': 'blocked-no-data',
                      'reason': 'No demonstrated local pre-tip primary-defender or position-on-court allowed-rate history; empty matchup_O2/pbp.'},
            'sq_3pm': {'status': 'blocked-no-data', 'reason': 'Locked PREREG: local shot location unavailable.'},
            'outcome_access': 'Only pre-2026-27 player-week results read; no holdout y, game scores, or settlements read.'}
    OUT.write_text(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    main()

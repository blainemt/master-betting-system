#!/usr/bin/env python3
"""Reconcile game-result keys and inspect injury-feed status values."""
import json
from collections import Counter
from pathlib import Path
import amendment_1 as a

games = a.schedule()
results = a.db('data/game_lines.db', "SELECT event_key FROM game_results WHERE sport='NBA' AND event_key LIKE 'nba:2026-%'")
missing = sorted(set(results.event_key) - set(games.key))
print('results:', len(results), 'matched:', len(games), 'unmatched:', missing)
assert not missing
paths = sorted(Path('data/raw/nba_v2/injuries').glob('*.json'))
statuses = Counter()
for path in paths:
    obj = json.loads(path.read_text())
    for team in obj.get('injuries', []):
        for item in team.get('injuries', []):
            statuses[item.get('status')] += 1
print('injury files:', len(paths), 'status counts:', dict(statuses))
import pandas as pd
players, team_pace = a.boxes(games)
sides = pd.concat([games[['gid', 'tip', 'home']].rename(columns={'home':'team'}), games[['gid','tip','away']].rename(columns={'away':'team'})]).sort_values('tip')
lookup = set(zip(team_pace.gid,team_pace.team))
raw = []
for row in sides.itertuples():
    previous = sides[(sides.team == row.team) & (sides.tip < row.tip-pd.Timedelta(hours=4))]
    raw.append(bool(len(previous) and (previous.iloc[-1].gid,row.team) in lookup))
sides['pace_available'] = raw
pace_by_game = sides.groupby('gid').pace_available.all()
saved = pd.read_parquet(a.OUT/'amendment_1_games.parquet').set_index('gid')
missed = pace_by_game & saved.pace_sum.isna()
print('pace joinable regardless of starter join:',int(pace_by_game.sum()),'missed by saved pace:',int(missed.sum()))

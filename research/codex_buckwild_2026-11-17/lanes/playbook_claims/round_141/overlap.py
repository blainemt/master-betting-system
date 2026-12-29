#!/usr/bin/env python3
"""Quote-only identifier overlap. Never queries outcome or network sources."""
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SOURCES = {
    'r137': BASE / 'round_137/frozen_cohort_2026-12-01.json',
    'r138': BASE / 'round_138/frozen_cohort_2026-12-01.json',
    'r139v3': BASE / 'round_139/frozen_cohort_v3_2026-12-01.json',
}

def ident(value):
    if not isinstance(value, (str, int)) or not str(value).strip():
        raise ValueError('missing identifier')
    return str(value).strip().upper()

def extract(name, path):
    raw = path.read_bytes()
    obj = json.loads(raw)
    rows = obj['rows']
    if not isinstance(rows, list):
        raise ValueError('rows must be a list')
    games, events, tickers = set(), set(), set()
    games_per_row = Counter()
    for row in rows:
        if name == 'r139v3':
            game, event = ident(row['game']), ident(row['event'])
            sides = [row['lower'], row['upper']]
            if any(ident(s['game']) != game or ident(s['event']) != event for s in sides):
                raise ValueError('pair identifier mismatch')
            row_tickers = [ident(s['ticker']) for s in sides]
            if row_tickers[0] == row_tickers[1]:
                raise ValueError('pair repeats ticker')
        else:
            game, event = ident(row['game_id']), ident(row['event'])
            series = ident(row['series'])
            if not event.startswith(series + '-'):
                raise ValueError('series mismatch')
            row_tickers = [ident(row['ticker'])]
        if any(not ticker.startswith(event + '-') for ticker in row_tickers):
            raise ValueError('event/ticker mismatch')
        games.add(game); events.add(event); tickers.update(row_tickers)
        games_per_row[game] += 1
    return {'sha256': hashlib.sha256(raw).hexdigest(), 'entries': len(rows),
            'games': games, 'events': events, 'tickers': tickers,
            'games_per_row': games_per_row}

cohorts = {name: extract(name, path) for name, path in SOURCES.items()}
summary = {}
for name, x in cohorts.items():
    counts = x['games_per_row']
    summary[name] = {'sha256': x['sha256'], 'entries': x['entries'],
        'unique_games': len(x['games']), 'unique_events': len(x['events']),
        'unique_tickers': len(x['tickers'])}
    if name == 'r139v3':
        summary[name].update(games_with_multiple_pairs=sum(v > 1 for v in counts.values()),
                             pairs_in_games_with_multiple_pairs=sum(v for v in counts.values() if v > 1),
                             max_pairs_per_game=max(counts.values(), default=0))
intersections = {}
for a, b in itertools.combinations(cohorts, 2):
    intersections[a + '__' + b] = {k: len(cohorts[a][k] & cohorts[b][k])
                                  for k in ('games', 'events', 'tickers')}
result = {'cohorts': summary, 'pairwise_intersections': intersections,
          'method': 'Exact uppercase identifiers; quote-only; no outcomes accessed.'}
print(json.dumps(result, indent=2, sort_keys=True))

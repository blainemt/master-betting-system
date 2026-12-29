"""Build conservative, date-batched NBA and NHL player-form training panels."""
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WINDOWS = (3, 5, 10, 20)
DECAY = 2 ** (-1 / 15)
MARKETS = {'nba': ('points', 'rebounds', 'assists', 'threes', 'pra'),
           'nhl': ('points',)}


def build(players, teams, fixed_eps=None):
    results, eps_all = [], {}
    for sport in ('nba', 'nhl'):
        panel = players[players.sport == sport].copy()
        team_panel = teams[teams.sport == sport].copy()
        eps = (fixed_eps[sport] if fixed_eps else
               {stat: 0.05 * float((panel[stat] / panel.exposure).mean())
                for stat in MARKETS[sport]})
        eps_all[sport] = eps
        hist = defaultdict(list)
        allowed = defaultdict(list)
        league = defaultdict(lambda: [0.0, 0])
        pace = defaultdict(list)
        pace_all = [0.0, 0]
        team_days = {day: group for day, group in team_panel.groupby('date')}
        for day, batch in panel.groupby('date', sort=True):
            for row in batch.itertuples(index=False):
                if not row.pos:
                    continue
                for stat in MARKETS[sport]:
                    past = hist[(row.pid, stat)]
                    career = [h for h in past if h[0] < row.season]
                    if not career:
                        continue
                    prior = float(np.mean([h[1] for h in career]))
                    current = [h for h in past if h[0] == row.season]
                    baseline = prior if len(current) < 15 else (sum(h[1] for h in current) + 10 * prior) / (len(current) + 10)
                    exposure = float(np.mean([h[2] for h in past]))
                    record = {'sport': sport, 'gid': row.gid, 'date': day,
                              'season': row.season, 'pid': row.pid, 'name': row.name,
                              'team': row.team, 'opponent': row.opp, 'position_group': row.pos,
                              'market': stat, 'actual': float(getattr(row, stat)),
                              'baseline_rate': baseline, 'baseline_exposure': exposure,
                              'baseline_mean': baseline * exposure}
                    for window in WINDOWS:
                        recent = past[-window:]
                        if len(recent) < max(2, window // 2):
                            continue
                        rates = np.array([h[1] for h in recent])
                        weights = np.array([h[2] for h in recent])
                        for kind in ('EQ', 'MW'):
                            value = float(rates.mean() if kind == 'EQ' else np.average(rates, weights=weights))
                            n_eff = len(recent) if kind == 'EQ' else weights.sum() / (24 if sport == 'nba' else 15)
                            shrunk = (n_eff * value + 10 * baseline) / (n_eff + 10)
                            record[f'F-{kind}-{window}'] = shrunk / max(baseline, eps[stat]) - 1
                    lk = (stat, row.pos)
                    d = allowed[(row.opp, *lk)]
                    total, count = league[lk]
                    if d and count and total > 0:
                        group_mean = total / count
                        w = DECAY ** np.arange(len(d) - 1, -1, -1)
                        n_eff = min(len(d), 30)
                        rate = (n_eff * np.average(d, weights=w) + 5 * group_mean) / (n_eff + 5)
                        record['M-DVP'] = rate / group_mean - 1
                        record['M-RATE'] = record['M-DVP']
                    hist_pace = pace[row.opp]
                    if hist_pace and pace_all[1] and pace_all[0] > 0:
                        avg = pace_all[0] / pace_all[1]
                        w = DECAY ** np.arange(len(hist_pace) - 1, -1, -1)
                        n_eff = min(len(hist_pace), 30)
                        value = (n_eff * np.average(hist_pace, weights=w) + 5 * avg) / (n_eff + 5)
                        record['M-PACE'] = value / avg - 1
                    if 'F-MW-10' in record and 'M-DVP' in record:
                        record['X-PRIM'] = record['F-MW-10'] * record['M-DVP']
                    results.append(record)
            for row in batch.itertuples(index=False):
                if not row.pos:
                    continue
                for stat in MARKETS[sport]:
                    value = float(getattr(row, stat))
                    if math.isfinite(value):
                        hist[(row.pid, stat)].append((row.season, value / row.exposure, row.exposure))
            for stat in MARKETS[sport]:
                groups = batch.dropna(subset=['pos']).groupby(['gid', 'opp', 'pos'])[[stat, 'exposure']].sum().reset_index()
                for row in groups.itertuples(index=False):
                    value = float(getattr(row, stat) / row.exposure)
                    allowed[(row.opp, stat, row.pos)].append(value)
                    league[(stat, row.pos)][0] += value
                    league[(stat, row.pos)][1] += 1
            for row in team_days.get(day, pd.DataFrame()).itertuples(index=False):
                if row.pace > 0:
                    pace[row.team].append(row.pace)
                    pace_all[0] += row.pace
                    pace_all[1] += 1
    return pd.DataFrame(results), eps_all


def main():
    players = pd.read_parquet(HERE / 'boxes_train_players.parquet')
    teams = pd.read_parquet(HERE / 'boxes_train_teams.parquet')
    assert (players.date < '2026-10-01').all()
    assert (teams.date < '2026-10-01').all()
    frame, eps_all = build(players, teams)
    frame.to_parquet(HERE / 'skater_train_panel.parquet', index=False)
    info = {'rows': len(frame), 'games': int(frame.gid.nunique()), 'eps_rate': eps_all,
            'as_of': 'all history updated after each calendar date',
            'limitations': 'Provisional training panel; baseline conversion, team coefficients, and beta fitting are not complete. NBA archived boxes use player-stat totals to estimate possessions. No model or beta is frozen.'}
    (HERE / 'skater_train_panel_manifest.json').write_text(json.dumps(info, indent=2) + '\n')
    print(json.dumps(info, indent=2))


if __name__ == '__main__':
    main()

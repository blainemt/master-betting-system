"""Build the pre-cutoff NFL player-form and matchup training panel.

Only 2020-2025 weekly files are opened. No 2026 season outcomes or prices
are loaded. All updates are batched by calendar date, a conservative as-of
rule that excludes other games on the target date.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from odds_hist.eval import norm

MARKETS = {
    'player_reception_yds': ('receiving_yards', {'WR', 'TE', 'RB'}),
    'player_receptions': ('receptions', {'WR', 'TE', 'RB'}),
    'player_rush_yds': ('rushing_yards', {'QB', 'RB', 'WR', 'TE'}),
    'player_pass_yds': ('passing_yards', {'QB'}),
}
WINDOWS = (3, 5, 10, 20)
DECAY = 2 ** (-1 / 15)


def group(position):
    if position in ('WR', 'TE'):
        return 'WRTE'
    return position if position in ('RB', 'QB') else None


def build(last_year=2025, end='2026-10-01', fixed_eps=None):
    sched = pd.read_csv(ROOT / 'data/raw/nfl_games.csv',
                        usecols=['game_id', 'season', 'gameday', 'gametime'])
    sched = sched[(sched.season >= 2020) & (sched.season <= last_year)]
    columns = ['game_id', 'player_id', 'player_display_name', 'position', 'team',
               'opponent_team', 'season', 'season_type', 'attempts', 'carries',
               'sacks_suffered', 'receiving_yards', 'receptions', 'rushing_yards',
               'passing_yards']
    pieces = []
    for year in range(2020, last_year + 1):
        source = ROOT / f'data/raw/nfl_week_{year}.csv'
        stats = pd.read_csv(source, usecols=columns,
                            low_memory=False)
        stats = stats.merge(sched[['game_id', 'gameday', 'gametime']], on='game_id',
                            how='inner', validate='many_to_one')
        stats = stats[(stats.gameday < end) & stats.gametime.notna()].copy()
        stats['name_key'] = stats.player_display_name.fillna('').map(norm)
        snaps = pd.read_csv(ROOT / f'data/raw/nfl_v2/snap_counts_{year}.csv',
                            usecols=['game_id', 'team', 'player', 'offense_snaps'])
        snaps['name_key'] = snaps.player.fillna('').map(norm)
        key = ['game_id', 'team', 'name_key']
        snaps = snaps[~snaps.duplicated(key, keep=False)]
        stats = stats.merge(snaps[key + ['offense_snaps']], on=key, how='left',
                            validate='many_to_one')
        pieces.append(stats)
    data = pd.concat(pieces, ignore_index=True)
    for column in ('attempts', 'carries', 'sacks_suffered', 'receiving_yards',
                   'receptions', 'rushing_yards', 'passing_yards', 'offense_snaps'):
        data[column] = pd.to_numeric(data[column], errors='coerce')
    data['position_group'] = data.position.map(group)
    eligible = data[(data.position_group.notna()) & (data.offense_snaps > 0)].copy()
    eps = {}
    for market, (stat, positions) in MARKETS.items():
        part = eligible[eligible.position.isin(positions)]
        eps[market] = (fixed_eps[market] if fixed_eps else
                       0.05 * float((part[stat] / part.offense_snaps).mean()))
    data['plays'] = data[['attempts', 'carries', 'sacks_suffered']].fillna(0).sum(axis=1)
    team_pace = data.groupby(['gameday', 'game_id', 'team', 'opponent_team'],
                             as_index=False).plays.sum()
    pace_days = {day: batch for day, batch in team_pace.groupby('gameday', sort=True)}
    histories = defaultdict(list)
    allowed = defaultdict(list)
    league = defaultdict(lambda: [0.0, 0.0])
    pace = defaultdict(list)
    pace_league = [0.0, 0]
    output = []
    for day, batch in eligible.groupby('gameday', sort=True):
        for row in batch.itertuples(index=False):
            for market, (stat, positions) in MARKETS.items():
                if row.position not in positions:
                    continue
                hist = histories[(row.player_id, market)]
                earlier_seasons = [h for h in hist if h[0] < row.season]
                if not earlier_seasons:
                    continue
                prior = float(np.mean([h[1] for h in earlier_seasons]))
                season = [h for h in hist if h[0] == row.season]
                base = prior if len(season) < 15 else (sum(h[1] for h in season) + 10 * prior) / (len(season) + 10)
                exposure = float(np.mean([h[2] for h in hist]))
                target = {'game_id': row.game_id, 'date': day, 'season': row.season,
                          'player_id': row.player_id, 'player': row.player_display_name,
                          'team': row.team, 'opponent': row.opponent_team,
                          'position_group': row.position_group, 'market': market,
                          'actual': float(getattr(row, stat)), 'baseline_rate': base,
                          'baseline_exposure': exposure, 'baseline_mean': base * exposure}
                for window in WINDOWS:
                    last = hist[-window:]
                    if len(last) < max(2, window // 2):
                        continue
                    rate = np.array([h[1] for h in last])
                    weight = np.array([h[2] for h in last])
                    for kind in ('EQ', 'MW'):
                        recent = float(rate.mean() if kind == 'EQ' else np.average(rate, weights=weight))
                        effective = len(last) if kind == 'EQ' else float(weight.sum() / 40)
                        shrunk = (effective * recent + 10 * base) / (effective + 10)
                        target[f'F-{kind}-{window}'] = shrunk / max(base, eps[market]) - 1
                lk = (market, row.position_group)
                opp = allowed[(row.opponent_team, *lk)]
                lg_sum, lg_count = league[lk]
                if opp and lg_count and lg_sum > 0:
                    overall = lg_sum / lg_count
                    weights = DECAY ** np.arange(len(opp) - 1, -1, -1)
                    ew = float(np.average(opp, weights=weights))
                    n_eff = min(len(opp), 30)
                    target['M-DVP'] = ((n_eff * ew + 5 * overall) / (n_eff + 5)) / overall - 1
                    target['M-RATE'] = target['M-DVP']
                opp_pace = pace[row.opponent_team]
                if opp_pace and pace_league[1]:
                    lg_pace = pace_league[0] / pace_league[1]
                    weights = DECAY ** np.arange(len(opp_pace) - 1, -1, -1)
                    ew = float(np.average(opp_pace, weights=weights))
                    n_eff = min(len(opp_pace), 30)
                    target['M-PACE'] = ((n_eff * ew + 5 * lg_pace) / (n_eff + 5)) / lg_pace - 1
                if 'F-MW-10' in target and 'M-DVP' in target:
                    target['X-PRIM'] = target['F-MW-10'] * target['M-DVP']
                output.append(target)
        # Batch all updates only after the entire date has been featurized.
        for row in batch.itertuples(index=False):
            for market, (stat, positions) in MARKETS.items():
                if row.position in positions:
                    value = float(getattr(row, stat))
                    if math.isfinite(value):
                        histories[(row.player_id, market)].append((row.season, value / row.offense_snaps, row.offense_snaps))
        for market, (stat, positions) in MARKETS.items():
            subset = batch[batch.position.isin(positions)]
            keys = ['game_id', 'opponent_team', 'position_group']
            groups = subset.groupby(keys)[[stat, 'offense_snaps']].sum().reset_index()
            for record in groups.itertuples(index=False):
                value = getattr(record, stat) / record.offense_snaps
                lk = (market, record.position_group)
                allowed[(record.opponent_team, *lk)].append(value)
                league[lk][0] += value
                league[lk][1] += 1
        for row in pace_days.get(day, pd.DataFrame()).itertuples(index=False):
            pace[row.team].append(row.plays)
            pace_league[0] += row.plays
            pace_league[1] += 1
    return pd.DataFrame(output), eps, len(eligible)


def main():
    panel, eps, eligible_count = build()
    panel.to_parquet(HERE / 'nfl_train_panel.parquet', index=False)
    metadata = {'source': '2020-2025 weekly player stats, snap counts and schedule',
                'latest_date': str(panel.date.max()), 'earliest_date': str(panel.date.min()),
                'rows': len(panel), 'games': int(panel.game_id.nunique()),
                'date_batching': True, 'eps_rate_by_market': eps,
                'snap_matched_positive_rows': eligible_count,
                'notes': 'No 2026 outcomes opened. Exposure is prior-career mean snaps; target-game snaps never enter a feature. M-DVP and M-RATE share the exact-stat rate series.'}
    (HERE / 'nfl_train_panel_manifest.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print(json.dumps(metadata, indent=2))


if __name__ == '__main__':
    main()

"""Date-batched training team features, with no 2026-27 outcome reads."""
import json
import sqlite3
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WINDOWS = (3, 5, 10, 20)
DECAY = 2 ** (-1 / 15)


def nfl_teams():
    stats = []
    for year in range(2020, 2026):
        columns = ['game_id', 'team', 'attempts', 'carries', 'sacks_suffered']
        frame = pd.read_csv(ROOT / f'data/raw/nfl_week_{year}.csv', usecols=columns)
        frame['plays'] = frame[['attempts', 'carries', 'sacks_suffered']].fillna(0).sum(axis=1)
        stats.append(frame.groupby(['game_id', 'team'], as_index=False).plays.sum())
    pace = pd.concat(stats, ignore_index=True).set_index(['game_id', 'team']).plays
    uri = f'file:{ROOT / "data/game_lines.db"}?mode=ro'
    con = sqlite3.connect(uri, uri=True)
    sql = '''SELECT e.source_event_id, e.game_date, e.season, e.home, e.away,
                    r.home_score, r.away_score
             FROM game_events e JOIN game_results r USING(event_key)
             WHERE e.sport = ? AND e.season BETWEEN ? AND ? AND e.game_date < ?'''
    rows = con.execute(sql, ('NFL', 2020, 2025, '2026-10-01')).fetchall()
    con.close()
    output = []
    for gid, day, season, home, away, hs, aws in rows:
        for tm, opp, score, is_home in ((home, away, hs, True), (away, home, aws, False)):
            if (gid, tm) not in pace or score is None:
                continue
            output.append({'sport': 'nfl', 'gid': gid, 'date': day, 'season': season,
                           'team': tm, 'opp': opp, 'home': is_home,
                           'score': float(score), 'pace': float(pace.loc[(gid, tm)])})
    return pd.DataFrame(output)


def build(teams, fixed_eps=None):
    teams = teams[teams.pace > 0].copy()
    # Pair score and pace, and discard incomplete games.
    opponent = teams[['sport', 'gid', 'team', 'score', 'pace']].rename(
        columns={'team': 'opp', 'score': 'opp_score', 'pace': 'opp_pace'})
    teams = teams.merge(opponent, on=['sport', 'gid', 'opp'], how='inner', validate='one_to_one')
    teams['game_pace'] = (teams.pace + teams.opp_pace) / 2
    teams['net_rate'] = 100 * (teams.score - teams.opp_score) / teams.game_pace
    teams['score_rate'] = teams.score / teams.game_pace
    teams['def_rate'] = 100 * teams.opp_score / teams.game_pace
    output, epsilon = [], {}
    for sport, all_rows in teams.groupby('sport'):
        eps = (fixed_eps[sport] if fixed_eps else
               {'net_rate': 0.05 * float(all_rows.net_rate.abs().mean()),
                'score_rate': 0.05 * float(all_rows.score_rate.mean()),
                'game_pace': 0.05 * float(all_rows.game_pace.mean())})
        epsilon[sport] = eps
        history = defaultdict(list)
        league = defaultdict(lambda: [0.0, 0])
        for day, batch in all_rows.groupby('date', sort=True):
            for row in batch.itertuples(index=False):
                old = history[row.team]
                prior = [h for h in old if h['season'] < row.season]
                current = [h for h in old if h['season'] == row.season]
                if not prior:
                    continue
                baseline = {}
                for stat in ('net_rate', 'score_rate', 'game_pace', 'score'):
                    prior_mean = float(np.mean([h[stat] for h in prior]))
                    baseline[stat] = prior_mean if len(current) < 15 else (sum(h[stat] for h in current) + 10 * prior_mean) / (len(current) + 10)
                rec = {'sport': sport, 'gid': row.gid, 'date': day, 'season': row.season,
                       'team': row.team, 'opponent': row.opp, 'home': row.home,
                       'score': row.score, 'opp_score': row.opp_score,
                       'baseline_score': baseline['score']}
                for window in WINDOWS:
                    recent = old[-window:]
                    if len(recent) < max(2, window // 2):
                        continue
                    weights = np.array([h['game_pace'] for h in recent])
                    lgpace = league['game_pace'][0] / league['game_pace'][1]
                    for kind in ('EQ', 'MW'):
                        n_eff = len(recent) if kind == 'EQ' else weights.sum() / lgpace
                        z = {}
                        for stat in ('net_rate', 'score_rate', 'game_pace'):
                            arr = np.array([h[stat] for h in recent])
                            value = float(arr.mean() if kind == 'EQ' else np.average(arr, weights=weights))
                            shrunk = (n_eff * value + 10 * baseline[stat]) / (n_eff + 10)
                            z[stat] = shrunk / max(baseline[stat], eps[stat]) - 1
                        rec[f'TF-{kind}-{window}-spread'] = z['net_rate']
                        rec[f'TF-{kind}-{window}-total'] = (z['game_pace'] + z['score_rate']) / 2
                opp = history[row.opp]
                if opp:
                    for stat, col in (('def_rate', 'TM-DEF'), ('game_pace', 'TM-PACE')):
                        total, n = league[stat]
                        if n and total > 0:
                            avg = total / n
                            vals = np.array([h[stat] for h in opp])
                            weights = DECAY ** np.arange(len(vals) - 1, -1, -1)
                            n_eff = min(len(vals), 30)
                            value = (n_eff * np.average(vals, weights=weights) + 5 * avg) / (n_eff + 5)
                            rec[col] = value / avg - 1
                    for market in ('spread', 'total'):
                        primary = f'TF-EQ-10-{market}'
                        if primary in rec and 'TM-DEF' in rec:
                            rec[f'TX-PRIM-{market}'] = rec[primary] * rec['TM-DEF']
                output.append(rec)
            for row in batch.itertuples(index=False):
                record = {'season': row.season, 'score': row.score, 'net_rate': row.net_rate,
                          'score_rate': row.score_rate, 'game_pace': row.game_pace,
                          'def_rate': row.def_rate}
                history[row.team].append(record)
                for stat in ('game_pace', 'def_rate'):
                    league[stat][0] += record[stat]
                    league[stat][1] += 1
    return pd.DataFrame(output), epsilon


def main():
    boxes = pd.read_parquet(HERE / 'boxes_train_teams.parquet')
    teams = pd.concat([boxes, nfl_teams()], ignore_index=True)
    assert (teams.date < '2026-10-01').all()
    frame, epsilon = build(teams)
    frame.to_parquet(HERE / 'team_train_panel.parquet', index=False)
    info = {'rows': len(frame), 'counts': frame.groupby('sport').gid.nunique().to_dict(),
            'eps': epsilon, 'as_of': 'entire day held back before state update',
            'limits': 'Provisional. No probability baseline or beta is fitted or frozen; NHL pace uses shots on goal, NFL pace uses plays, NBA uses estimated possessions.'}
    (HERE / 'team_train_panel_manifest.json').write_text(json.dumps(info, indent=2) + '\n')
    print(json.dumps(info, indent=2))


if __name__ == '__main__':
    main()

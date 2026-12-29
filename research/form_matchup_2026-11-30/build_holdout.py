"""Extend the frozen train feature definitions through 2026-11-27."""
import json
import sys
from pathlib import Path

import pandas as pd

import parse_train_boxes
import train_nfl_panel
import train_skater_panels
import train_team_panel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
START = '2026-10-01'
END = '2026-11-28'


def nfl_team_history():
    base = train_team_panel.nfl_teams()
    frame = pd.read_csv(ROOT / 'data/raw/nfl_week_2026.csv',
                        usecols=['game_id', 'team', 'attempts', 'carries', 'sacks_suffered'])
    frame['plays'] = frame[['attempts', 'carries', 'sacks_suffered']].fillna(0).sum(axis=1)
    pace = frame.groupby(['game_id', 'team']).plays.sum()
    schedule = pd.read_csv(ROOT / 'data/raw/nfl_games.csv',
                           usecols=['game_id', 'gameday', 'season', 'home_team',
                                    'away_team', 'home_score', 'away_score'])
    schedule = schedule[(schedule.season == 2026) & (schedule.gameday < END)]
    rows = schedule[['game_id', 'gameday', 'season', 'home_team', 'away_team',
                     'home_score', 'away_score']].itertuples(index=False, name=None)
    out = []
    for gid, day, season, home, away, hs, aws in rows:
        for tm, opp, score, is_home in ((home, away, hs, True), (away, home, aws, False)):
            if (gid, tm) in pace and pd.notna(score):
                out.append({'sport': 'nfl', 'gid': gid, 'date': day, 'season': season,
                            'team': tm, 'opp': opp, 'home': is_home,
                            'score': float(score), 'pace': float(pace.loc[(gid, tm)])})
    return pd.concat([base, pd.DataFrame(out)], ignore_index=True)


def main():
    frozen = json.loads((HERE / 'betas.json').read_text())
    assert frozen['holdout_scoring_authorized'] and frozen['state'] == 'frozen'
    players, teams = [], []
    for extract in (parse_train_boxes.nba, parse_train_boxes.nhl):
        p, t = extract('2026-09-01', END)
        players.extend(p)
        teams.extend(t)
    p_all = pd.concat([pd.read_parquet(HERE / 'boxes_train_players.parquet'),
                       pd.DataFrame(players)], ignore_index=True)
    t_all = pd.concat([pd.read_parquet(HERE / 'boxes_train_teams.parquet'),
                       pd.DataFrame(teams)], ignore_index=True)
    assert (p_all.date < END).all() and (t_all.date < END).all()
    if '--teams-only' not in sys.argv:
        eps = json.loads((HERE / 'skater_train_panel_manifest.json').read_text())['eps_rate']
        skaters, _ = train_skater_panels.build(p_all, t_all, eps)
        skaters = skaters[(skaters.date >= START) & (skaters.date < END)]
        skaters.to_parquet(HERE / 'skater_holdout_panel.parquet', index=False)
        eps = json.loads((HERE / 'nfl_train_panel_manifest.json').read_text())['eps_rate_by_market']
        nfl, _, _ = train_nfl_panel.build(last_year=2026, end=END, fixed_eps=eps)
        nfl = nfl[(nfl.date >= START) & (nfl.date < END)]
        nfl.to_parquet(HERE / 'nfl_holdout_panel.parquet', index=False)
    eps = json.loads((HERE / 'team_train_panel_manifest.json').read_text())['eps']
    team_history = pd.concat([t_all, nfl_team_history()], ignore_index=True)
    team_panel, _ = train_team_panel.build(team_history, eps)
    team_panel = team_panel[(team_panel.date >= START) & (team_panel.date < END)]
    team_panel.to_parquet(HERE / 'team_holdout_panel.parquet', index=False)
    print('teams', len(team_panel), team_panel.date.min(), team_panel.date.max(), flush=True)


if __name__ == '__main__':
    main()

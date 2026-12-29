"""Phase 3 data assembly per term (reuses phase-2 builders; as-of features only)."""
import numpy as np, pandas as pd
from p2_core import prep
D = '/workspace/master-betting/research/matchup_features'
SRC = {'nba': f'{D}/scratch_calib_nba_dabble.pkl', 'nhl': f'{D}/scratch_calib_nhl_dabble.pkl', 'nba_feat': f'{D}/scratch_features.pkl'}

def nba_form():
    from p2_form import build, NBA
    pg = pd.read_pickle(f'{D}/scratch_player_games.pkl').sort_values(['name', 'date'])
    x, _ = build(pd.read_pickle(SRC['nba']), pg, NBA); return x

def nba_b2b():
    return prep(pd.read_pickle(SRC['nba_feat']))

def nhl_b2b():
    g = pd.read_pickle(f'{D}/scratch_nhl_games.pkl')
    td = g[['team', 'date']].drop_duplicates().sort_values(['team', 'date']); td['d'] = pd.to_datetime(td.date)
    td['b2b'] = ((td.d - td.groupby('team').d.shift(1)).dt.days == 1).astype(int)
    y = prep(pd.read_pickle(SRC['nhl']))
    y['gd'] = pd.to_datetime(y.start_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    tm = g[['name', 'date', 'team']].drop_duplicates(['name', 'date']).rename(columns={'name': 'player', 'date': 'gd'})
    y = y.merge(tm, on=['player', 'gd'], how='left').merge(td[['team', 'date', 'b2b']].rename(columns={'date': 'gd'}), on=['team', 'gd'], how='left')
    y['b2b'] = y.b2b.fillna(0); return y

def nhl_all():
    return prep(pd.read_pickle(SRC['nhl']))

DATA = {'nba_form_ewm3': nba_form, 'nba_b2b': nba_b2b, 'nhl_b2b_side': nhl_b2b, 'nhl_points_under_cal': nhl_all}

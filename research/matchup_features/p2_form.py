"""Item 4: recent form vs the model's own projection. form = EWM (half-life 3 games ~ 5-10 game weighting) and plain last-5 /
last-10 means of the market's stat over prior games only; feature = log((form+0.5)/(projected_stat+0.5)), signed by side.
Also minutes/TOI trend is item 1. projected_stat comes from pick_log (read-only pull, pull_projection.py)."""
import json, numpy as np, pandas as pd
from p2_core import prep, run, table
D = '/workspace/master-betting/research/matchup_features'
NBA = {'player_points': ['pts'], 'player_rebounds': ['reb'], 'player_assists': ['ast'], 'player_threes': ['tpm'],
       'player_points_rebounds_assists': ['pts', 'reb', 'ast'], 'player_points_rebounds': ['pts', 'reb'], 'player_points_assists': ['pts', 'ast'],
       'player_rebounds_assists': ['reb', 'ast'], 'player_steals': ['stl'], 'player_blocks': ['blk']}
NHL = {'player_points': ['pts'], 'player_shots_on_goal': ['sog']}

def form_feats(x, logs, smap):
    G = logs.groupby('name'); out = []
    for (nm, dt, mk) in x[['player', 'pt_date', 'mkt']].drop_duplicates().itertuples(index=False):
        if nm not in G.groups or mk not in smap: continue
        h = G.get_group(nm); h = h[h.date < dt]
        v = h[smap[mk]].sum(axis=1, min_count=len(smap[mk])).dropna().values
        if len(v) < 3: continue
        out.append(dict(player=nm, pt_date=dt, mkt=mk, f_ewm3=pd.Series(v).ewm(halflife=3, adjust=False).mean().iloc[-1],
                        f_l5=v[-5:].mean(), f_l10=v[-10:].mean(), f_season=v.mean(), n_form=len(v)))
    return pd.DataFrame(out)

def build(x, logs, smap):
    x = prep(x); x['mkt'] = x.market.str.replace('PROP:', '', regex=False)
    x = x[x.projected_stat.notna()].copy()
    x = x.merge(form_feats(x, logs, smap), on=['player', 'pt_date', 'mkt'], how='left'); cov = float(x.f_ewm3.notna().mean())
    lp = lambda a: np.log((a + .5) / (x.projected_stat.clip(lower=0) + .5))
    for k in ('f_ewm3', 'f_l5', 'f_l10', 'f_season'): x['g_' + k] = lp(x[k]).fillna(0).clip(-1.5, 1.5)
    s = x.sgn
    x['x_ewm'] = s * x.g_f_ewm3; x['x_l5'] = s * x.g_f_l5; x['x_l10'] = s * x.g_f_l10
    x['x_hot'] = s * (x.g_f_l5 - x.g_f_season)  # streak relative to own season, beyond projection
    return x, cov

if __name__ == '__main__':
    res = {}
    pg = pd.read_pickle(f'{D}/scratch_player_games.pkl').sort_values(['name', 'date'])
    x, cov = build(pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl'), pg, NBA)
    sets = {'F_form_ewm': ['x_ewm'], 'F_form_l5': ['x_l5'], 'F_form_l10': ['x_l10'], 'F_form_ewm_hot': ['x_ewm', 'x_hot']}
    m = lambda t: {'form_above_proj_25pct': (t.g_f_ewm3 > .22).values, 'form_below_proj_25pct': (t.g_f_ewm3 < -.29).values}
    r = run(x, sets, m); r['coverage'] = dict(rows_with_projection=int(len(x)), with_form=cov); res['nba'] = r
    print('NBA', r['coverage']); print(table(r))
    ng = pd.read_pickle(f'{D}/scratch_nhl_games.pkl').sort_values(['name', 'date'])
    y, cov = build(pd.read_pickle(f'{D}/scratch_calib_nhl_dabble.pkl'), ng, NHL)
    r = run(y, sets, m); r['coverage'] = dict(rows_with_projection=int(len(y)), with_form=cov); res['nhl'] = r
    print('NHL', r['coverage']); print(table(r))
    json.dump(res, open(f'{D}/phase2_form.json', 'w'), indent=1)
    for lg in ('nba', 'nhl'):
        for blk in ('fixed', 'walk_forward'):
            for k in ('B1_recal', 'F_form_ewm'):
                mm = res[lg][blk]['models'][k]; print(lg, blk, k, {kk: v for kk, v in mm.items() if kk.startswith('form_')})

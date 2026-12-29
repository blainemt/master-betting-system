"""Item 3: does the base model mis-price back-to-backs? (candidate base-model correction, NOT a promotion)
Bias = mean(hit - p) on rows where the player's team / opponent is on a B2B, for raw model and walk-forward B1, by side,
with game-clustered bootstrap CIs. Then test B2B correction terms (signed by side) on top of B1, fixed split + walk-forward.
NBA: schedule from ESPN scoreboards (features.py). NHL: own-team B2B from NHL stats API team game dates."""
import json, numpy as np, pandas as pd
from p2_core import prep, run, table, predict
D = '/workspace/master-betting/research/matchup_features'

def wf_b1(df):
    days = sorted(df.pt_date.unique()); out = pd.Series(np.nan, index=df.index)
    for i, dd in enumerate(days):
        if i < 4: continue
        tr = df[df.pt_date < dd]; m = df.pt_date == dd
        out[m] = predict(tr, df[m], [])[0]
    return out

def bias(y, p, g, B=1000, seed=3):
    r = y - p; ug = np.unique(g); idx = [np.where(g == u)[0] for u in ug]; rng = np.random.default_rng(seed)
    bs = [r[np.concatenate([idx[k] for k in rng.integers(0, len(ug), len(ug))])].mean() for _ in range(B)]
    return dict(n=int(len(y)), games=int(len(ug)), hit=round(float(y.mean()), 4), mean_p=round(float(p.mean()), 4),
                bias=round(float(r.mean()), 4), ci=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)])

def bias_table(x, slices):
    out = {}
    w = x[x.p_wf.notna()]
    for nm, m in slices.items():
        for side in ('over', 'under', 'all'):
            mm = m & (True if side == 'all' else (x.selection == side))
            h = x[mm]; hw = w[mm.reindex(w.index)]
            if len(h) < 20: continue
            out[f'{nm}|{side}'] = dict(raw_all_days=bias(h.y.values.astype(float), h.p0.values, h.event_id.values),
                                       b1_walkforward=bias(hw.y.values.astype(float), hw.p_wf.values, hw.event_id.values) if len(hw) >= 20 else None)
    return out

if __name__ == '__main__':
    res = {}
    # NBA
    x = pd.read_pickle(f'{D}/scratch_features.pkl'); x = prep(x)
    for c in ('b2b', 'opp_b2b'): x[c] = x[c].fillna(0)
    x['p_wf'] = wf_b1(x)
    sl = {'team_b2b': x.b2b == 1, 'opp_b2b': x.opp_b2b == 1, 'neither': (x.b2b == 0) & (x.opp_b2b == 0)}
    res['nba_bias'] = bias_table(x, sl)
    x['x_b2b'] = x.sgn * x.b2b; x['x_opp_b2b'] = x.sgn * x.opp_b2b
    x['x_b2b_side'] = x.b2b * (x.selection == 'over')  # unsigned: lets over/under differ
    sets = {'F_b2b': ['x_b2b'], 'F_b2b_both': ['x_b2b', 'x_opp_b2b']}
    res['nba_test'] = run(x, sets, lambda t: {'team_b2b': (t.b2b == 1).values, 'opp_b2b': (t.opp_b2b == 1).values})
    res['nba_counts'] = dict(rows=int(len(x)), team_b2b=int(x.b2b.sum()), opp_b2b=int(x.opp_b2b.sum()))
    print('NBA', res['nba_counts']); print(table(res['nba_test']))
    # NHL
    g = pd.read_pickle(f'{D}/scratch_nhl_games.pkl')
    td = g[['team', 'date']].drop_duplicates().sort_values(['team', 'date']); td['d'] = pd.to_datetime(td.date)
    td['b2b'] = ((td.d - td.groupby('team').d.shift(1)).dt.days == 1).astype(int)
    y = prep(pd.read_pickle(f'{D}/scratch_calib_nhl_dabble.pkl'))
    pt = g.sort_values('date').groupby('name').tail(1000)[['name', 'date', 'team']]
    # player's team on target date: team of the player's game on that ET date (the target game itself; team identity only, not outcome)
    tm = pt.rename(columns={'name': 'player', 'date': 'gd'})
    y['gd'] = pd.to_datetime(y.start_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    y = y.merge(tm, on=['player', 'gd'], how='left').merge(td[['team', 'date', 'b2b']].rename(columns={'date': 'gd'}), on=['team', 'gd'], how='left')
    y['b2b'] = y.b2b.fillna(0); y['p_wf'] = wf_b1(y)
    res['nhl_bias'] = bias_table(y, {'team_b2b': y.b2b == 1, 'not_b2b': y.b2b == 0})
    y['x_b2b'] = y.sgn * y.b2b
    res['nhl_test'] = run(y, {'F_b2b': ['x_b2b']}, lambda t: {'team_b2b': (t.b2b == 1).values})
    res['nhl_counts'] = dict(rows=int(len(y)), team_known=float(y.team.notna().mean()), team_b2b=int(y.b2b.sum()))
    print('NHL', res['nhl_counts']); print(table(res['nhl_test']))
    json.dump(res, open(f'{D}/phase2_b2b.json', 'w'), indent=1)
    for lg in ('nba_bias', 'nhl_bias'):
        for k, v in res[lg].items(): print(lg, k, 'raw', v['raw_all_days'], '| B1wf', v['b1_walkforward'])

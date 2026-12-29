"""IDEA-2026-12-08-273 (NHL part): first/second game back after missing >= 3 straight team games. Does a decayed-history TOI
projection (EWM half-life 5 of prior TOI, mimicking models/v2/nhl/v3_features.py decayed TOI; the model's own TOI projection
is not logged in pick_log) overstate TOI in G1/G2 back? Residual = actual TOI - projected, game-clustered bootstrap.
Plus hit-minus-p on live Dabble rows for G1/G2-back players (raw model and walk-forward B1). NFL part not done (snap data
pipeline not checked this round)."""
import json, numpy as np, pandas as pd
from p2_core import prep, predict
from p2_b2b import wf_b1, bias
D = '/workspace/master-betting/research/matchup_features'
g = pd.read_pickle(f'{D}/scratch_nhl_games.pkl').sort_values(['playerId', 'date'])
td = g[['team', 'date']].drop_duplicates().sort_values(['team', 'date'])
td['tg_idx'] = td.groupby('team').cumcount()
g = g.merge(td, on=['team', 'date'], how='left')
g['prev_idx'] = g.groupby('playerId').tg_idx.shift(1)
g['missed'] = g.tg_idx - g.prev_idx - 1  # team games missed before this game (same team only)
g.loc[g.groupby('playerId').team.shift(1) != g.team, 'missed'] = np.nan  # traded: unknown
g['proj_toi'] = g.groupby('playerId').toi.transform(lambda s: s.shift(1).ewm(halflife=5, adjust=False).mean())
g['n_prior'] = g.groupby('playerId').cumcount()
g['back'] = 0
g.loc[g.missed >= 3, 'back'] = 1
g['back2'] = g.groupby('playerId').back.shift(1).fillna(0).astype(int) * (g.missed == 0)
g.loc[g.back2 == 1, 'back'] = 2
e = g[(g.n_prior >= 5) & g.proj_toi.notna()].copy(); e['resid'] = e.toi - e.proj_toi
out = {}
for k, nm in ((1, 'G1_back'), (2, 'G2_back'), (0, 'regular')):
    h = e[e.back == k]
    out[nm] = bias(h.toi.values, h.proj_toi.values, h.gameId.values) | {'note': 'bias = mean actual TOI - projected TOI (minutes)'}
    out[nm]['pct_of_proj'] = round(float(h.resid.mean() / h.proj_toi.mean()), 4)
# live rows
y = prep(pd.read_pickle(f'{D}/scratch_calib_nhl_dabble.pkl'))
y['gd'] = pd.to_datetime(y.start_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
flag = g[['name', 'date', 'back']].drop_duplicates(['name', 'date']).rename(columns={'name': 'player', 'date': 'gd'})
y = y.merge(flag, on=['player', 'gd'], how='left'); y['back'] = y.back.fillna(0)  # flag from schedule history (pre-game knowable)
y['p_wf'] = wf_b1(y)
for k, nm in ((1, 'G1_back'), (2, 'G2_back'), (0, 'regular')):
    for side in ('over', 'under'):
        h = y[(y.back == k) & (y.selection == side)]; hw = h[h.p_wf.notna()]
        if len(h) >= 15:
            out[f'live_{nm}_{side}'] = dict(raw=bias(h.y.values.astype(float), h.p0.values, h.event_id.values),
                                            b1_wf=bias(hw.y.values.astype(float), hw.p_wf.values, hw.event_id.values) if len(hw) >= 15 else None)
json.dump(out, open(f'{D}/phase2_idea273_nhl_return.json', 'w'), indent=1)
for k, v in out.items(): print(k, v)

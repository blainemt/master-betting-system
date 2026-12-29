"""IDEA-211 same-player joint simulator: fit (rolling origin) on NBA ESPN player box scores through Nov 30 2026 ONLY.
Source: research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet (read-only; prepare.py NOT run).
Model per player-game:
  minutes M ~ Normal(m_hat, s_m) clipped [0, 48]; m_hat = EWMA of prior minutes (half-life H games), s_m^2 = EW var + s0^2.
  per-minute rates r_k for k in {3PM, 2PM, FTM, REB, AST}: shrunk EWMA, r = (EW counts + K*league_rate) / (EW minutes + K).
  counts c_k ~ Poisson(r_k * M * G * S_k * (Z if k in scoring)), G ~ Gamma(mean 1, var v_g) shared by all stats,
  Z ~ Gamma(mean 1, var v_s) shared by 3PM/2PM/FTM, S_k ~ Gamma(mean 1, var v_k) own shock.
  PTS = 3*3PM + 2*2PM + FTM.
Fit: (H, K) by rolling-origin Poisson deviance (each game predicted only from earlier games; game dates Nov 5-30, >=3 prior games);
v_g, v_s, v_k by method of moments on rolling-origin residuals conditional on realised minutes; s0 by moments on minutes residuals.
Outputs: params.json, player_states.parquet (state as of end of Nov 30 2026). Seeded; deterministic."""
import os, json, hashlib, numpy as np, pandas as pd
H_ = os.path.dirname(os.path.abspath(__file__))
SRC = '/workspace/master-betting/research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet'
d = pd.read_parquet(SRC)
d = d[(d.completed == True) & (d.did_not_play != True)].copy()
d['min'] = pd.to_numeric(d.minutes, errors='coerce'); d = d[d['min'] > 0]
def made(s): return pd.to_numeric(s.str.split('-').str[0], errors='coerce')
d['c3'] = made(d.fg3); d['fgm'] = made(d.fg); d['cft'] = made(d.ft); d['c2'] = d.fgm - d.c3
d['creb'] = pd.to_numeric(d.reb, errors='coerce'); d['cast'] = pd.to_numeric(d.ast, errors='coerce'); d['pts_obs'] = pd.to_numeric(d.pts, errors='coerce')
d = d.dropna(subset=['c3', 'c2', 'cft', 'creb', 'cast', 'min'])
d['t'] = pd.to_datetime(d.date_utc); d['pdate'] = (d.t.dt.tz_localize(None) - pd.Timedelta(hours=8)).dt.date.astype(str) if d.t.dt.tz is None else (d.t.dt.tz_convert('America/Los_Angeles')).dt.date.astype(str)
d = d[d.pdate <= '2026-11-30'].sort_values(['athlete_id', 't'])
assert ((3 * d.c3 + 2 * d.c2 + d.cft) == d.pts_obs).mean() > 0.99
ST = ['c3', 'c2', 'cft', 'creb', 'cast']
def states(df, H, K, shift=True):
    g = df.groupby('athlete_id', sort=False); a = np.log(2) / H; out = {}
    def ew(col): 
        x = g[col].transform(lambda s: s.ewm(alpha=1 - np.exp(-a), adjust=True).mean())
        return g[col].transform(lambda s: s.ewm(alpha=1 - np.exp(-a), adjust=True).mean().shift(1)) if shift else x
    out['m_hat'] = ew('min'); out['n_prior'] = g.cumcount() if shift else g.cumcount() + 1
    sq = df.assign(m2=df['min'] ** 2); out['m2'] = sq.groupby('athlete_id', sort=False)['m2'].transform(lambda s: s.ewm(alpha=1 - np.exp(-a), adjust=True).mean().shift(1 if shift else 0))
    lr = {k: df[k].sum() / df['min'].sum() for k in ST}
    neff = np.minimum(out['n_prior'], H / np.log(2) * 1.0)
    for k in ST:
        out['r_' + k] = (ew(k) * neff + K * lr[k] / 30.0 * 0 + 0) if False else (ew(k) * neff + K * lr[k]) / (out['m_hat'] * neff + K)
    return pd.DataFrame(out, index=df.index), lr
fitwin = d.pdate >= '2026-11-05'
best = None; grid = []
for H in (5, 10, 20):
    for K in (60, 200, 600):
        S, lr = states(d, H, K); m = fitwin & (S.n_prior >= 3)
        dev = 0.0
        for k in ST:
            E = (S['r_' + k] * S.m_hat)[m].clip(1e-6); c = d.loc[m, k]
            dev += float((2 * (np.where(c > 0, c * np.log(np.maximum(c, 1e-12) / E), 0) - (c - E))).sum())
        grid.append(dict(H=H, K=K, deviance=dev, n=int(m.sum())))
        if best is None or dev < best[2]: best = (H, K, dev)
H, K, _ = best; S, lr = states(d, H, K); m = fitwin & (S.n_prior >= 3); X = d[m]; Sm = S[m]
E = {k: (Sm['r_' + k] * X['min']).values for k in ST}; C = {k: X[k].values for k in ST}; R = {k: C[k] - E[k] for k in ST}
def cv(a, b): return float(np.mean(R[a] * R[b]) / np.mean(E[a] * E[b]))
scor = ['c3', 'c2', 'cft']; nons = ['creb', 'cast']
cross_sn = np.mean([cv(a, b) for a in scor for b in nons] + [cv('creb', 'cast')])
v_g = max(cross_sn, 0.0)
cross_ss = np.mean([cv('c3', 'c2'), cv('c3', 'cft'), cv('c2', 'cft')])
v_s = max(cross_ss - v_g, 0.0)
v_k = {}
for k in ST:
    tot = float(np.mean(R[k] ** 2 - E[k]) / np.mean(E[k] ** 2)); v_k[k] = max(tot - v_g - (v_s if k in scor else 0), 0.0)
mres = (X['min'] - Sm.m_hat).values; ewvar = (Sm.m2 - Sm.m_hat ** 2).clip(lower=0).values
s0 = float(np.sqrt(max(np.mean(mres ** 2) - np.mean(ewvar), 1.0)))
params = dict(H_games=H, K_minutes=K, v_g=v_g, v_s=v_s, v_k=v_k, s0_minutes=s0, league_rate_per_min=lr, grid=grid, fit_rows=int(m.sum()), fit_dates='2026-11-05..2026-11-30',
              raw_moments=dict(cross_scoring_nonscoring=float(cross_sn), cross_scoring=float(cross_ss)), source=SRC, source_sha256=hashlib.sha256(open(SRC, 'rb').read()).hexdigest(),
              data_through_pacific_date=str(d.pdate.max()), n_player_games=len(d))
F, _ = states(d, H, K, shift=False); last = d.assign(**{c: F[c] for c in F.columns}).groupby('athlete_id').tail(1)
last = last.assign(var_m=(last.m2 - last.m_hat ** 2).clip(lower=0))
P = last[['athlete_id', 'athlete_name', 'team_abbr', 'pdate', 'm_hat', 'var_m', 'n_prior'] + ['r_' + k for k in ST]].reset_index(drop=True)
P.to_parquet(os.path.join(H_, 'player_states.parquet'), index=False)
json.dump(params, open(os.path.join(H_, 'params.json'), 'w'), indent=1, default=float)
print(json.dumps({k: v for k, v in params.items() if k != 'grid'}, indent=1, default=float)); print(pd.DataFrame(grid)); print(len(P), 'players')

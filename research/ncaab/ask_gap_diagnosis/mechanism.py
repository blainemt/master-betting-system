#!/usr/bin/env python3
"""NS-5 mechanism: reliability, width, home/neutral, tier, early season, walk-forward recalibration/blend, ask calibration.
Paper only. Reads fresh_contracts.parquet (built by diagnose.py)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'research/cbb'))
from model import gt_probability
SEED, B = 20261223, 2000
EPS = 1e-6

def brier(p, y): return (p - y) ** 2
def ll(p, y):
    p = np.clip(p, EPS, 1 - EPS); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def cboot(df, col, seed=SEED):
    g = df.groupby('game_id')[col].agg(['sum', 'count'])
    s, c = g['sum'].to_numpy(float), g['count'].to_numpy(float)
    k = len(s); obs = s.sum() / c.sum()
    if k < 2: return dict(mean=float(obs), lo=None, hi=None)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bs = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return dict(mean=float(obs), lo=float(lo), hi=float(hi))
def gboot_stat(df, fn, seed=SEED):
    """Game-clustered bootstrap of an arbitrary statistic fn(df)->float."""
    games = df.game_id.unique(); k = len(games)
    groups = {g: d for g, d in df.groupby('game_id')}
    rng = np.random.default_rng(seed)
    obs = fn(df); vals = []
    for _ in range(B // 4):
        pick = rng.integers(0, k, size=k)
        parts = [groups[games[i]].assign(game_id=j) for j, i in enumerate(pick)]
        try: vals.append(fn(pd.concat(parts, ignore_index=True)))
        except Exception: pass
    lo, hi = np.nanquantile(vals, [0.025, 0.975])
    return dict(mean=float(obs), lo=float(lo), hi=float(hi), draws=len(vals))

fr = pd.read_parquet(HERE / 'fresh_contracts.parquet')
G = pd.read_parquet(ROOT / 'data/cbb/games.parquet').set_index('game_id')
out = {}

# ---------- reliability curves (contract-level, YES side) on model p, ask, mid
def rel_table(d, col, bins=(0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1.0001)):
    x = d.copy(); x['b'] = pd.cut(x[col], bins, right=False).astype(str)
    rows = []
    for b, dd in x.groupby('b'):
        r = cboot(dd.assign(gap=dd[col] - dd.outcome), 'gap')
        rows.append(dict(bin=b, n=int(len(dd)), games=int(dd.game_id.nunique()), mean_p=float(dd[col].mean()), hit=float(dd.outcome.mean()),
                         p_minus_hit=r))
    return rows

def fit_logit(X, y, w=None, ridge=1e-6):
    beta = np.zeros(X.shape[1])
    for _ in range(100):
        p = expit(X @ beta)
        g = X.T @ (y - p) - ridge * beta
        W = p * (1 - p)
        H = (X * W[:, None]).T @ X + ridge * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10: break
    return beta

def calib_logit(d, col):
    """Logistic recalibration: y ~ a + b*logit(p). slope<1 => overconfident; returns a,b with game-clustered SE via bootstrap."""
    def fit(dd):
        X = np.column_stack([np.ones(len(dd)), logit(np.clip(dd[col].to_numpy(float), 1e-4, 1 - 1e-4))])
        return fit_logit(X, dd.outcome.to_numpy(float))
    p = fit(d)
    games = d.game_id.unique(); k = len(games); groups = dict(tuple(d.groupby('game_id')))
    rng = np.random.default_rng(SEED); A, Bs = [], []
    for _ in range(300):
        pick = rng.integers(0, k, size=k)
        dd = pd.concat([groups[games[i]] for i in pick], ignore_index=True)
        try:
            q = fit(dd); A.append(q[0]); Bs.append(q[1])
        except Exception: pass
    return dict(intercept=float(p[0]), intercept_ci=[float(np.quantile(A, .025)), float(np.quantile(A, .975))],
                slope=float(p[1]), slope_ci=[float(np.quantile(Bs, .025)), float(np.quantile(Bs, .975))])

rel = {}
scopes = {'FULLGAME_3': ['GAME', 'SPREAD', 'TOTAL'], 'GAME': ['GAME'], 'SPREAD': ['SPREAD'], 'TOTAL': ['TOTAL'],
          '1H': ['1H'], '1HSPREAD': ['1HSPREAD'], '1HTOTAL': ['1HTOTAL'], 'TEAMTOTAL': ['TEAMTOTAL'], 'ALL': None}
for nm, mk in scopes.items():
    d = fr if mk is None else fr[fr.market.isin(mk)]
    rel[nm] = dict(n=int(len(d)), games=int(d.game_id.nunique()),
                   model=dict(table=rel_table(d, 'p_model'), logit=calib_logit(d, 'p_model')),
                   ask=dict(table=rel_table(d, 'ya'), logit=calib_logit(d, 'ya')),
                   mid=dict(table=rel_table(d, 'mid'), logit=calib_logit(d, 'mid')))
    print(nm, 'model', {k: (round(v, 3) if isinstance(v, float) else [round(x, 3) for x in v]) for k, v in rel[nm]['model']['logit'].items()},
          'ask', {k: (round(v, 3) if isinstance(v, float) else [round(x, 3) for x in v]) for k, v in rel[nm]['ask']['logit'].items()},
          'mid', {k: (round(v, 3) if isinstance(v, float) else [round(x, 3) for x in v]) for k, v in rel[nm]['mid']['logit'].items()}, flush=True)
out['reliability'] = rel

# ---------- game-level residual diagnostics (one row per game)
gm = fr.drop_duplicates('game_id')[['game_id', 'pt_date', 'neutral', 'min_games', 'tier', 'mean_margin', 'sd_margin', 'mean_total', 'sd_total',
                                    'mean_h1_margin', 'sd_h1_margin', 'mean_h1_total', 'sd_h1_total']].copy()
gm = gm.join(G[['home_score', 'away_score', 'home_h1', 'away_h1', 'home_conference', 'away_conference']], on='game_id')
gm = gm[gm.home_score.notna()]
gm['margin'] = gm.home_score - gm.away_score
gm['total'] = gm.home_score + gm.away_score
gm['h1_margin'] = gm.home_h1 - gm.away_h1
gm['h1_total'] = gm.home_h1 + gm.away_h1
MAJOR = {2, 4, 7, 8, 23}
gm['major_signed'] = np.select([gm.home_conference.isin(MAJOR) & ~gm.away_conference.isin(MAJOR),
                                gm.away_conference.isin(MAJOR) & ~gm.home_conference.isin(MAJOR)], [1.0, -1.0], 0.0)
res = {}
def resid_stats(d, act, mean, sd):
    e = (d[act] - d[mean]).dropna()
    s = d.loc[e.index, sd]
    z = e / s
    se = e.std() / np.sqrt(len(e))
    return dict(n_games=int(len(e)), bias_actual_minus_model=float(e.mean()), bias_ci=[float(e.mean() - 1.96 * se), float(e.mean() + 1.96 * se)],
                empirical_sd=float(e.std()), model_sd_mean=float(s.mean()), sd_ratio=float(np.sqrt((z ** 2).mean())),
                z_var=float((z ** 2).mean()))
for lab, act, mean, sd in [('margin', 'margin', 'mean_margin', 'sd_margin'), ('total', 'total', 'mean_total', 'sd_total'),
                          ('h1_margin', 'h1_margin', 'mean_h1_margin', 'sd_h1_margin'), ('h1_total', 'h1_total', 'mean_h1_total', 'sd_h1_total')]:
    dd = gm.dropna(subset=[act])
    r = {'ALL': resid_stats(dd, act, mean, sd)}
    for v in [False, True]:
        r[f'neutral={v}'] = resid_stats(dd[dd.neutral == v], act, mean, sd)
    for t in sorted(dd.tier.dropna().unique()):
        r[f'tier={t}'] = resid_stats(dd[dd.tier == t], act, mean, sd)
    for b, lab2 in [((-1, 5), 'min_games<=5'), ((5, 8), 'min_games6-8'), ((8, 999), 'min_games9+')]:
        r[lab2] = resid_stats(dd[(dd.min_games > b[0]) & (dd.min_games <= b[1])], act, mean, sd)
    if 'margin' in lab:
        for v, l2 in [(1.0, 'home_major_vs_away_nonmajor'), (-1.0, 'away_major_vs_home_nonmajor')]:
            r[l2] = resid_stats(dd[dd.major_signed == v], act, mean, sd)
        mm = dd[dd.major_signed != 0].copy()
        mm['maj_minus_non_actual'] = mm.margin * mm.major_signed
        mm['maj_minus_non_model'] = mm.mean_margin * mm.major_signed
        e = mm.maj_minus_non_actual - mm.maj_minus_non_model
        r['major_minus_nonmajor_margin_bias'] = dict(n_games=int(len(e)), bias=float(e.mean()),
                                                     ci=[float(e.mean() - 1.96 * e.std() / np.sqrt(len(e))), float(e.mean() + 1.96 * e.std() / np.sqrt(len(e)))],
                                                     actual_mean=float(mm.maj_minus_non_actual.mean()), model_mean=float(mm.maj_minus_non_model.mean()))
    res[lab] = r
    for k, v in r.items(): print(lab, k, {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()}, flush=True)
out['residuals'] = res
gm.to_parquet(HERE / 'game_residuals.parquet', index=False)
json.dump(out, open(HERE / 'results_mechanism.json', 'w'), indent=1, default=str)

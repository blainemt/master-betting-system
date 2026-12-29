#!/usr/bin/env python3
"""NS-5 walk-forward recalibration / width / blend tests (PREREG M1, M2, M6, M7). Paper only.
Expanding window by PT tip date; first 5 PT dates are burn-in. Every fit uses strictly earlier PT dates."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'research/cbb'))
from model import gt_probability
SEED, B, BURN = 20261223, 2000, 5
EPS = 1e-6

def brier(p, y): return (p - y) ** 2
def ll(p, y):
    p = np.clip(p, EPS, 1 - EPS); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def cboot(df, col, seed=SEED):
    g = df.groupby('game_id')[col].agg(['sum', 'count'])
    s, c = g['sum'].to_numpy(float), g['count'].to_numpy(float)
    k = len(s); obs = s.sum() / c.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bs = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return dict(mean=float(obs), lo=float(lo), hi=float(hi))

def fit_logit(X, y, ridge=1e-4):
    beta = np.zeros(X.shape[1]); beta[1] = 1.0 if X.shape[1] > 1 else 0
    for _ in range(100):
        p = expit(X @ beta)
        g = X.T @ (y - p) - ridge * beta
        H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(X.shape[1])
        step = np.linalg.solve(H, g); beta += step
        if np.max(np.abs(step)) < 1e-10: break
    return beta

fr = pd.read_parquet(HERE / 'fresh_contracts.parquet')
L = lambda p: logit(np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4))

# ---------- width-only rescale: recompute p with sd * s, s chosen on earlier dates to minimize LL (per market family)
def p_with_scale(d, s):
    ser, side = d.series.values, d.side.values
    p = np.full(len(d), np.nan)
    m = ser == 'KXNCAAMBGAME'
    ph = gt_probability(d.mean_margin.values, d.sd_margin.values * s, 0, no_ties=True)
    p[m] = np.where(side[m] == 1, ph[m], 1 - ph[m])
    m = ser == 'KXNCAAMBSPREAD'
    p[m] = gt_probability(side[m] * d.mean_margin.values[m], d.sd_margin.values[m] * s, d.strike.values[m])
    m = ser == 'KXNCAAMBTOTAL'
    p[m] = gt_probability(d.mean_total.values[m], d.sd_total.values[m] * s, d.strike.values[m])
    m1 = ser == 'KXNCAAMB1H'
    tie = m1 & d.ticker.str.endswith('-TIE').values
    mu, sd = d.mean_h1_margin.values, d.sd_h1_margin.values * s
    from scipy.stats import norm
    bnd = lambda x: norm.cdf(x)
    zero_lo, zero_hi = (-0.5 - mu) / sd, (0.5 - mu) / sd
    p_tie = bnd(zero_hi) - bnd(zero_lo)
    p_home = norm.sf((0.5 - mu) / sd)
    p_away = norm.cdf((-0.5 - mu) / sd)
    p[tie] = p_tie[tie]
    mh = m1 & ~tie & (side == 1); ma = m1 & ~tie & (side == -1)
    p[mh] = p_home[mh]; p[ma] = p_away[ma]
    m = ser == 'KXNCAAMB1HSPREAD'
    p[m] = gt_probability(side[m] * d.mean_h1_margin.values[m], d.sd_h1_margin.values[m] * s, d.strike.values[m], no_ties=False)
    m = ser == 'KXNCAAMB1HTOTAL'
    p[m] = gt_probability(d.mean_h1_total.values[m], d.sd_h1_total.values[m] * s, d.strike.values[m], no_ties=False)
    return p  # TEAMTOTAL left as official (nan -> fallback)

SGRID = np.round(np.arange(0.80, 1.31, 0.01), 2)

def run_scope(d, name, width=True):
    dates = sorted(d.pt_date.unique())
    test_dates = dates[BURN:]
    parts = []
    fits = []
    for dt in test_dates:
        tr, te = d[d.pt_date < dt], d[d.pt_date == dt].copy()
        ytr = tr.outcome.to_numpy(float)
        # R1 Platt on model
        b1 = fit_logit(np.column_stack([np.ones(len(tr)), L(tr.p_model)]), ytr)
        te['p_platt'] = expit(b1[0] + b1[1] * L(te.p_model))
        # R2 blend model + mid
        b2 = fit_logit(np.column_stack([np.ones(len(tr)), L(tr.p_model), L(tr.mid)]), ytr)
        te['p_blend'] = expit(b2[0] + b2[1] * L(te.p_model) + b2[2] * L(te.mid))
        # R3 blend model + ask
        b3 = fit_logit(np.column_stack([np.ones(len(tr)), L(tr.p_model), L(tr.ya)]), ytr)
        te['p_blend_ask'] = expit(b3[0] + b3[1] * L(te.p_model) + b3[2] * L(te.ya))
        # R4 mid-only recalibration (is the market itself miscalibrated?)
        b4 = fit_logit(np.column_stack([np.ones(len(tr)), L(tr.mid)]), ytr)
        te['p_midcal'] = expit(b4[0] + b4[1] * L(te.mid))
        # R5 market-anchored: mid + model disagreement
        b5 = fit_logit(np.column_stack([np.ones(len(tr)), L(tr.mid), L(tr.p_model) - L(tr.mid)]), ytr)
        te['p_anchor'] = expit(b5[0] + b5[1] * L(te.mid) + b5[2] * (L(te.p_model) - L(te.mid)))
        rec = dict(date=dt, platt=b1.tolist(), blend_mid=b2.tolist(), blend_ask=b3.tolist(), midcal=b4.tolist(), anchor=b5.tolist())
        if width:
            best, bl = 1.0, np.inf
            for s in SGRID:
                pw = p_with_scale(tr, s)
                ok = ~np.isnan(pw)
                v = ll(pw[ok], ytr[ok]).mean()
                if v < bl: bl, best = v, s
            pw = p_with_scale(te, best)
            te['p_width'] = np.where(np.isnan(pw), te.p_model, pw)
            rec['width_s'] = float(best)
        fits.append(rec)
        parts.append(te)
    t = pd.concat(parts, ignore_index=True)
    y = t.outcome.to_numpy(float)
    res = dict(scope=name, n=int(len(t)), games=int(t.game_id.nunique()), n_days=int(t.pt_date.nunique()), test_dates=[test_dates[0], test_dates[-1]],
               brier_ask=float(brier(t.ya, y).mean()), brier_mid=float(brier(t.mid, y).mean()), brier_model=float(brier(t.p_model, y).mean()), fits=fits)
    cands = ['p_model', 'p_platt', 'p_blend', 'p_blend_ask', 'p_midcal', 'p_anchor'] + (['p_width'] if width else [])
    for cnd in cands:
        t['dB_ask'] = brier(t[cnd], y) - brier(t.ya, y)
        t['dLL_ask'] = ll(t[cnd], y) - ll(t.ya, y)
        t['dB_mid'] = brier(t[cnd], y) - brier(t.mid, y)
        t['dLL_mid'] = ll(t[cnd], y) - ll(t.mid, y)
        t['dB_model'] = brier(t[cnd], y) - brier(t.p_model, y)
        t['dLL_model'] = ll(t[cnd], y) - ll(t.p_model, y)
        res[cnd] = {k: cboot(t, k) for k in ['dB_ask', 'dLL_ask', 'dB_mid', 'dLL_mid', 'dB_model', 'dLL_model']}
        res[cnd]['brier'] = float(brier(t[cnd], y).mean())
    gap = res['p_model']['dB_ask']['mean']
    for cnd in cands[1:]:
        res[cnd]['gap_removed_frac_brier'] = float(1 - res[cnd]['dB_ask']['mean'] / gap) if gap else None
    return res, t

out = {}
tables = []
scopes = [('FULLGAME_3', ['GAME', 'SPREAD', 'TOTAL']), ('GAME', ['GAME']), ('SPREAD', ['SPREAD']), ('TOTAL', ['TOTAL']),
          ('1H', ['1H']), ('1HSPREAD', ['1HSPREAD']), ('1HTOTAL', ['1HTOTAL']), ('TEAMTOTAL', ['TEAMTOTAL']), ('ALL', None)]
for nm, mk in scopes:
    d = fr if mk is None else fr[fr.market.isin(mk)]
    res, t = run_scope(d.copy(), nm, width=(nm != 'TEAMTOTAL'))
    out[nm] = res
    t.to_parquet(HERE / f'wf_preds_{nm}.parquet', index=False)
    print('=====', nm, 'n', res['n'], 'games', res['games'], 'days', res['n_days'], res['test_dates'])
    for cnd in [k for k in res if k.startswith('p_')]:
        r = res[cnd]
        f = lambda x: f"{x['mean']:+.5f} [{x['lo']:+.5f},{x['hi']:+.5f}]"
        print(f"  {cnd:<12} dB_ask={f(r['dB_ask'])} dLL_ask={f(r['dLL_ask'])} dB_mid={f(r['dB_mid'])} dB_vs_model={f(r['dB_model'])} dLL_vs_model={f(r['dLL_model'])}"
              + (f" removed={r['gap_removed_frac_brier']:.2f}" if r.get('gap_removed_frac_brier') is not None else ''))
    last = res['fits'][-1]
    print('  last fit', {k: ([round(x, 3) for x in v] if isinstance(v, list) else v) for k, v in last.items()})
    if 'width_s' in last: print('  width_s path', [x['width_s'] for x in res['fits']])
json.dump(out, open(HERE / 'results_walkforward.json', 'w'), indent=1, default=str)

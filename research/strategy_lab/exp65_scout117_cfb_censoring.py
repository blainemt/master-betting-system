#!/usr/bin/env python3
"""Exp 65 = Scout #117 (Arscott, SSRN 4197428, CFB censoring bias in team totals). PAPER / READ-ONLY, no network.
Full paper NOT read (only the abstract via the scout); this is a cheap sanity check, not a replication.
Data: research/historical_trends/data/games_cfb.parquet (closing spread, total, scores; no team-total lines or prices).
PREREG (declared before computing; ONE look):
 - Implied team total (ITT): home = total/2 - s/2, away = total/2 + s/2, where s = home spread in the 'home line' convention. The sign
   convention is checked once on TRAIN by corr(s, hs - as) (must be negative); this uses outcomes only for the sign.
 - TRAIN = seasons 2021-2025 (REG + post as in file). HOLDOUT = season 2026, EXCLUDING game dates 2026-11-28 and 2026-11-29 (barred).
 - Censored model: score X ~ N(mu, sigma^2) floored at 0, mu = ITT. sigma = Tobit MLE on TRAIN with mu fixed at ITT (one parameter).
   Bias b = E[max(0, X)] - ITT = sigma*phi(mu/sigma) + mu*Phi(mu/sigma) - mu.
 - Rule frozen before HOLDOUT: bet OVER the ITT when b >= 0.25 pt. Hit = score > ITT; pushes (score == ITT) dropped.
 - Report per b-bucket [0,0.05), [0.05,0.25), [0.25,1), >=1: n, over rate, mean(score - ITT), game-clustered bootstrap 95% CI
   (2,000 draws, seed 117), TRAIN and HOLDOUT separately. Break-even at -110 = 0.5238 (sportsbook proxy; NOT Kalshi).
 - Signal-vs-actual only. Beats-the-Kalshi-ask is NOT scorable: KXNCAAFTEAMTOTAL settled markets start 2026-11-24 (public GET
   2026-12-01), no stamped ask history on the box. IDEA-56: print window; HOLDOUT n_days < 14 -> TOO SHORT.
COUNTERARGUMENT: ITT from total and spread is a proxy for the real team-total line; books shade team totals; scores of 0-3 are rare
in CFB so censoring bias is tiny except for very low ITT; a 55% claim over two decades is unlikely to survive 2021+.
"""
import os, json, numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import minimize_scalar
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
d = pd.read_parquet(os.path.join(R, 'research/historical_trends/data/games_cfb.parquet')).dropna(subset=['spread', 'total', 'hs', 'as_'])
d['date'] = pd.to_datetime(d.date)
tr0 = d[d.season.between(2021, 2025)]; sgn = np.corrcoef(tr0.spread, tr0.hs - tr0.as_)[0, 1]
s = d.spread if sgn < 0 else -d.spread
L = pd.concat([pd.DataFrame(dict(gid=d.gid, season=d.season, date=d.date, itt=d.total / 2 - s / 2, score=d.hs)),
               pd.DataFrame(dict(gid=d.gid, season=d.season, date=d.date, itt=d.total / 2 + s / 2, score=d.as_))])
L = L[L.itt > 0]
TR = L[L.season.between(2021, 2025)]; HO = L[(L.season == 2026) & ~L.date.dt.strftime('%Y-%m-%d').isin(['2026-11-28', '2026-11-29'])]
def nll(sig, x):
    mu, y = x.itt.values, x.score.values; z = y == 0
    return -(norm.logcdf(-mu[z] / sig).sum() + (norm.logpdf((y[~z] - mu[~z]) / sig) - np.log(sig)).sum())
sig = minimize_scalar(lambda v: nll(v, TR), bounds=(3, 30), method='bounded').x
for x in (TR, HO):
    x['b'] = sig * norm.pdf(x.itt / sig) + x.itt * norm.cdf(x.itt / sig) - x.itt
def summ(x, seed=117):
    x = x[x.score != x.itt]; out = {}
    for lab, lo, hi in (('0-0.05', 0, .05), ('0.05-0.25', .05, .25), ('0.25-1', .25, 1), ('>=1', 1, 1e9), ('RULE b>=0.25', .25, 1e9)):
        y = x[(x.b >= lo) & (x.b < hi)]
        if len(y) < 5: out[lab] = dict(n=len(y)); continue
        g = y.groupby('gid').agg(h=('score', lambda v: 0), n=('score', 'size')); hits = (y.score > y.itt).groupby(y.gid).sum(); res = (y.score - y.itt).groupby(y.gid).sum()
        ids = hits.index.values; rng = np.random.default_rng(seed); bo, br = [], []
        for _ in range(2000):
            k = rng.choice(len(ids), len(ids)); bo.append(hits.values[k].sum() / g.n.values[k].sum()); br.append(res.values[k].sum() / g.n.values[k].sum())
        out[lab] = dict(n=len(y), games=len(ids), over_rate=round(float((y.score > y.itt).mean()), 4), over_ci=[round(float(q), 4) for q in np.percentile(bo, [2.5, 97.5])],
                        mean_resid=round(float((y.score - y.itt).mean()), 3), resid_ci=[round(float(q), 3) for q in np.percentile(br, [2.5, 97.5])],
                        mean_itt=round(float(y.itt.mean()), 2))
    return out
OUT = dict(sign_corr_spread_vs_margin=round(float(sgn), 3), sigma_tobit_train=round(float(sig), 3), breakeven_minus110=0.5238,
           train=dict(window=[str(TR.date.min().date()), str(TR.date.max().date())], n_days=int(TR.date.nunique()), n_games=int(TR.gid.nunique()), cells=summ(TR)),
           holdout=dict(window=[str(HO.date.min().date()), str(HO.date.max().date())], n_days=int(HO.date.nunique()), n_games=int(HO.gid.nunique()), cells=summ(HO)),
           kalshi='NOT SCORABLE: no stamped KXNCAAFTEAMTOTAL ask history (settled markets from 2026-11-24)')
r = OUT['holdout']['cells'].get('RULE b>=0.25', {})
OUT['verdict_signal_vs_actual'] = ('TOO SHORT' if OUT['holdout']['n_days'] < 14 else
    ('SUPPORTED (signal only)' if r.get('over_ci', [0])[0] > 0.5238 else ('NOT CONFIRMED' if r.get('n', 0) >= 5 else 'NO HOLDOUT ROWS')))
json.dump(OUT, open(os.path.join(H, 'exp65_scout117_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))

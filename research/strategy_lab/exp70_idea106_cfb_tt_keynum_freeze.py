#!/usr/bin/env python3
"""Exp 70 = IDEA-106 freeze step (2021-25 CFB only; no Kalshi data, no 2026 outcomes). PAPER / READ-ONLY.
Data: research/historical_trends/data/games_cfb.parquet, seasons 2021-2025. Implied team total ITT = total/2 -/+ spread/2 (sign convention
checked as in Exp 65). For each ITT bin (<17, 17-24, 24-31, 31-38, >=38) and integer k in 7..52: empirical P(score >= k) vs the smooth model
mean over rows of 1 - Phi((k - 0.5 - ITT)/sigma_bin), sigma_bin = sd(score - ITT) within the bin. diff_pp = 100*(emp - smooth).
FROZEN RUNG LIST = cells with n_bin >= 300, |diff_pp| >= 2.0 AND a binomial z >= 2 (|emp - smooth| / sqrt(smooth(1-smooth)/n) >= 2).
Direction: diff > 0 -> Kalshi 'over k-0.5' YES side; diff < 0 -> NO side. Output exp70_idea106_frozen_rungs.json (used by PREREG_IDEA106).
"""
import os, json, numpy as np, pandas as pd
from scipy.stats import norm
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
d = pd.read_parquet(os.path.join(R, 'research/historical_trends/data/games_cfb.parquet')).dropna(subset=['spread', 'total', 'hs', 'as_'])
d = d[d.season.between(2021, 2025)]; sgn = np.corrcoef(d.spread, d.hs - d.as_)[0, 1]; s = d.spread if sgn < 0 else -d.spread
L = pd.concat([pd.DataFrame(dict(itt=d.total / 2 - s / 2, score=d.hs)), pd.DataFrame(dict(itt=d.total / 2 + s / 2, score=d.as_))])
L = L[L.itt > 0]; L['bin'] = pd.cut(L.itt, [0, 17, 24, 31, 38, 200], right=False, labels=['<17', '17-24', '24-31', '31-38', '>=38']).astype(str)
cells, frozen = [], []
for b, g in L.groupby('bin'):
    sig = float((g.score - g.itt).std())
    for k in range(7, 53):
        emp = float((g.score >= k).mean()); sm = float((1 - norm.cdf((k - 0.5 - g.itt) / sig)).mean()); n = len(g)
        z = (emp - sm) / np.sqrt(max(sm * (1 - sm), 1e-9) / n); c = dict(bin=b, k=k, n=n, sigma=round(sig, 2), emp=round(emp, 4), smooth=round(sm, 4), diff_pp=round(100 * (emp - sm), 2), z=round(float(z), 2))
        cells.append(c)
        if n >= 300 and abs(c['diff_pp']) >= 2 and abs(z) >= 2: frozen.append(dict(c, side='yes' if emp > sm else 'no', rung=f'over {k - 0.5}'))
OUT = dict(seasons='2021-2025', sign_corr=round(float(sgn), 3), n_team_games=len(L), frozen=frozen, all_cells=cells)
json.dump(OUT, open(os.path.join(H, 'exp70_idea106_frozen_rungs.json'), 'w'), indent=1)
print(len(L), len(frozen)); [print(f) for f in frozen]

#!/usr/bin/env python3
"""Exp 43b POST-HOC (after seeing Exp 43; descriptive, no verdict weight): YES-side-only cells of the Exp 43 graded set, since real tickets use
mostly YES floors (A14/BIG44). Same r (fee-adjusted, pts), game-cluster bootstrap B=2000 seed 591."""
import os, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); D = pd.read_csv(os.path.join(H, 'exp43_cache/graded_sides.csv')); D = D[D.side == 'yes']
def cell(x):
    g = x.groupby('gm').r.agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(591)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); dd = pd.to_datetime(x.day)
    return dict(n=len(x), n_games=int(x.gm.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), fee_adj_pts=round(float(x.r.mean()), 2),
                ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2), date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=int(dd.dt.date.nunique()))
OUT = dict(yes_by_band={b: cell(D[D.band == b]) for b in sorted(D.band.unique())}, yes_by_series={s: cell(D[D.series == s]) for s in sorted(D.series.unique()) if (D.series == s).sum() >= 30},
           yes_nba=cell(D[D.lg == 'nba']), yes_nhl=cell(D[D.lg == 'nhl']))
json.dump(OUT, open(os.path.join(H, 'exp43b_posthoc_yes_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))

#!/usr/bin/env python3
"""Exp 41b POST-HOC (written after seeing Exp 41 Part B; not preregistered, no verdict weight): is the model-above-ask bucket worse
than the rest? diff = (hit-ask | d>=+2, model<.95) - (hit-ask | d<+2), paired game-cluster bootstrap B=2000 seed 581. Same data/filters as exp41."""
import os, json, gzip, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
k = pd.read_parquet(os.path.join(R, 'research/mass_search/data/k_legs.parquet')); k = k[k.league == 'nba'][['day', 'ticker', 'ask', 'model_p', 'y']]
g = json.load(gzip.open(os.path.join(H, 'exp39_cache/leg_grades_2026-11-29.json.gz')))
g = pd.DataFrame([dict(day='2026-11-29', ticker=x['ticker'], ask=x['ask'], model_p=x['model_p'], y={'win': 1, 'loss': 0}.get(x['grade'])) for x in g if x.get('league') == 'nba'])
D = pd.concat([k, g]); D = D[D.ask.between(0.0300001, 0.9699999) & D.model_p.notna() & D.y.isin([0, 1])].copy()
D['r'] = (D.y.astype(float) - D.ask) * 100; D['d'] = (D.model_p - D.ask) * 100; D['gm'] = D.ticker.str.split('-').str[1]
D['top'] = (D.d >= 2 - 1e-12) & (D.model_p < .95); D['rest'] = D.d < 2 - 1e-12
G = D.groupby('gm').apply(lambda x: pd.Series(dict(st=x.r[x.top].sum(), nt=x.top.sum(), sr=x.r[x.rest].sum(), nr=x.rest.sum())))
est = G.st.sum() / G.nt.sum() - G.sr.sum() / G.nr.sum(); rng = np.random.default_rng(581); o = []
for _ in range(2000):
    s = G.iloc[rng.integers(0, len(G), len(G))]; o.append(s.st.sum() / s.nt.sum() - s.sr.sum() / s.nr.sum())
o = np.sort(o); OUT = dict(top_minus_rest_pts=round(float(est), 2), ci=[round(float(o[50]), 2), round(float(o[1949]), 2)], n_top=int(G.nt.sum()), n_rest=int(G.nr.sum()), games=len(G),
                           rest_hit_minus_ask=round(float(G.sr.sum() / G.nr.sum()), 2))
json.dump(OUT, open(os.path.join(H, 'exp41b_posthoc_relative_results.json'), 'w'), indent=1); print(OUT)

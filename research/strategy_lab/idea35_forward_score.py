#!/usr/bin/env python3
"""IDEA-35 forward scorer, exactly per PREREG_IDEA35_NHL_FORWARD.md (frozen 2026-11-29 06:26:30 PST). Interim only until >=10 nights & >=300 top legs.
Also prints a per-sport 'favourites hit - raw ask' refresh on forward nights (descriptive). PAPER / RESEARCH ONLY."""
import json, os, sys, numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, SL)
from exp11_idea32_under import load
EPS = 1e-4; clip = lambda p: np.clip(np.asarray(p, float), EPS, 1 - EPS); logit = lambda p: np.log(clip(p) / (1 - clip(p))); sig = lambda z: 1 / (1 + np.exp(-z))
COEF = dict(primary=(1.2661, -0.1877), secondary=(1.1908, -0.1406))
def boot(v, cl, B=2000, seed=35):
    df = pd.DataFrame(dict(v=v, c=cl)).groupby('c')['v'].agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values
    if len(S) < 3: return None
    r = np.random.default_rng(seed); o = np.sort([S[i].sum() / N[i].sum() for i in (r.integers(0, len(S), len(S)) for _ in range(B))])
    return [round(float(o[int(.025 * B)]), 4), round(float(o[int(.975 * B)]), 4)]
def llr(p, y): p = clip(p); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
K, _ = load(); F = K[K.date >= '2026-11-28'].copy()
res = dict(prereg='PREREG_IDEA35_NHL_FORWARD.md', interim=True, nights=sorted(F.date.unique().tolist()))
N = F[(F.sport == 'nhl') & F.model.notna()].copy()
res['nhl_n'] = int(len(N)); res['nhl_games'] = int(N.gk.nunique()); res['nhl_nights'] = int(N.date.nunique())
hm = (N.hit - N.ask).values
for name, (a, c) in COEF.items():
    fp = sig(a * logit(N.p_dv.values) + c); e = fp - N.ask.values; o = {}
    for lab, m in [('ge1', e >= .01), ('ge2', e >= .02), ('ge3', e >= .03), ('lt1', e < .01), ('all', np.ones(len(e), bool))]:
        o[lab] = dict(n=int(m.sum()), games=int(N.gk[m].nunique()), hit_minus_ask_pts=round(float(hm[m].mean() * 100), 2) if m.any() else None,
                      ci_game_pts=[x * 100 for x in boot(hm[m], N.gk.values[m])] if m.sum() > 5 and N.gk[m].nunique() >= 3 else None)
    y = N.hit.values.astype(float); d1 = llr(fp, y) - llr(N.p_dv.values, y); d2 = llr(fp, y) - llr(N.ask.values, y)
    o['ll_fit_minus_devig'] = [round(float(d1.mean()), 5), boot(d1, N.gk.values)]; o['ll_fit_minus_ask'] = [round(float(d2.mean()), 5), boot(d2, N.gk.values)]
    res[name] = o
res['fav_refresh_by_sport'] = {s: dict(n=int(len(g)), games=int(g.gk.nunique()), hit_minus_ask_pts=round(float((g.hit - g.ask).mean() * 100), 2),
                                       ci_game_pts=[x * 100 for x in (boot((g.hit - g.ask).values, g.gk.values) or [np.nan, np.nan])]) for s, g in F.groupby('sport')}
json.dump(res, open(os.path.join(SL, 'idea35_forward_results.json'), 'w'), indent=1)
print(json.dumps(res, indent=1))

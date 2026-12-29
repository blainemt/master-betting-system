#!/usr/bin/env python3
"""Exp 71: independent re-check of research/blindspots/2026-12-01_same-game-clustering-real-tickets.md (D = 1.517 on 3,613 legs / 454 games;
441 all-hit vs 447.5 expected over 887 same-game legsets). PAPER / READ-ONLY, no network. Data: Market Scout's leg file
/workspace/scratch/market_scout_2026-12-01/sweep2_legs.json (264 combo tickets; legs with result and 1-min candle ask). My code.
Definitions: sport = series prefix (KXNBA/KXNHL/KXNFL/KXNCAAF/KXNCAAMB/other); game key = (sport, ticker.split('-')[1]); binary-settled and
priced legs only (0 < ask < 1). D: unique (leg, side) per game across all tickets; q = 1 - ask mean-shifted to the observed miss rate;
D = sum_g (M_g - E_g)^2 / sum_g V_g; null 1,000 independent sims (seed 71). Env MULTI=1: D only on games with >= 2 unique legs (output *_multi.json). All-hit: per (ticket, game) legset of >= 2 legs where every leg
is priced and binary (variant: also legsets of size 1), observed all-hit vs product of asks; also the Exp 47 copula (rho 0.0325).
"""
import os, json, math, numpy as np, pandas as pd
from scipy.stats import norm
H = os.path.dirname(os.path.abspath(__file__))
S = json.load(open('/workspace/scratch/market_scout_2026-12-01/sweep2_legs.json'))
def sport(t):
    for k, v in (('KXNCAAMB', 'cbb'), ('KXNCAAF', 'cfb'), ('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl')):
        if t.startswith(k): return v
    return 'other'
rows = [dict(combo=c['combo'], leg=l['leg'], side=l.get('side'), res=l.get('result'), a=l.get('ask')) for c in S for l in c['legs']]
X = pd.DataFrame(rows); X['g'] = X.leg.map(lambda t: (sport(t), t.split('-')[1] if t.count('-') else t)).astype(str)
X['ok'] = X.res.isin(['yes', 'no']) & X.a.notna() & (X.a > 0) & (X.a < 1); X['hit'] = (X.res == X.side).astype(int)
U = X[X.ok].drop_duplicates(['leg', 'side']).copy(); U['miss'] = 1 - U.hit; q = 1 - U.a.values; U['q'] = np.clip(q + (U.miss.mean() - q.mean()), 1e-4, 1 - 1e-4)
U = U[U.groupby('g').leg.transform('size') >= (2 if os.environ.get('MULTI') else 1)]
gr = U.groupby('g'); M = gr.miss.sum(); E = gr.q.sum(); V = gr.q.apply(lambda v: (v * (1 - v)).sum()); D = float(((M - E) ** 2).sum() / V.sum())
rng = np.random.default_rng(71); idx = list(gr.indices.values()); qv = U.q.values; sims = []
for _ in range(1000):
    m = np.array([(rng.random(len(i)) < qv[i]).sum() for i in idx]); sims.append(float(((m - E.values) ** 2).sum() / V.sum()))
GX, GW = np.polynomial.hermite_e.hermegauss(60); GW = GW / GW.sum()
def cop(ps, rho=0.0325):
    z = norm.ppf(np.clip(ps, 1e-6, 1 - 1e-6))[:, None]; return float((np.prod(norm.cdf((z - math.sqrt(rho) * GX[None, :]) / math.sqrt(1 - rho)), 0) * GW).sum())
def allhit(minsize):
    o = e = ec = 0; n = 0
    for (cb, g), d in X.groupby(['combo', 'g']):
        if len(d) < minsize or not d.ok.all(): continue
        n += 1; o += int(d.hit.all()); e += float(np.prod(d.a.values)); ec += cop(d.a.values)
    return dict(legsets=n, all_hit=o, exp_product=round(e, 1), ratio=round(o / e, 3), exp_copula=round(ec, 1), ratio_copula=round(o / ec, 3))
OUT = dict(D=dict(legs=len(U), games=int(U.g.nunique()), D=round(D, 3), null_2_5_97_5=[round(float(v), 3) for v in np.percentile(sims, [2.5, 97.5])], p=float(np.mean(np.array(sims) >= D))),
           allhit_size_ge2=allhit(2), allhit_size_ge1=allhit(1))
json.dump(OUT, open(os.path.join(H, 'exp71_samegame_allhit_verify' + ('_multi' if os.environ.get('MULTI') else '') + '.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))

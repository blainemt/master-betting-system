#!/usr/bin/env python3
"""Exp 100 (IDEA-133 same-game dependence crossing point). Nov 6-27 only (Exp 47's k table included Nov 28-30 and is NOT cited). PAPER / READ-ONLY.
Stacks: k sides of DISTINCT players (one random side/rung per player), from exp43 all-band table (S-2h snapshot).
 same-game = all k from one game; cross-game = k from k distinct games on one night. Lift R = sum(all-hit) / sum(prod ask) (model-free, raw ask product);
 R_cal = R / h_pool^k (removes the per-leg calibration so only dependence is left). Cluster bootstrap B=1000: same -> game; cross -> night.
Copula arm: NOT recomputed here (Model Researcher owns the joint model); this k-curve is model-free.  Pools: CHALK ask in [.80,.99]; MID ask in [.35,.80)."""
import os, sys, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); import lpe2_load; from lpe_common import holdout_line
D = lpe2_load.load(); D = D[(D.day >= '2026-11-06') & (D.day <= '2026-11-27') & D.binary].copy()
rng = np.random.default_rng(133)
POOLS = {'CHALK_.80-.99': (0.80, 0.99), 'MID_.35-.80': (0.35, 0.80)}
KS = {'CHALK_.80-.99': [2, 3, 4, 6, 8, 10, 12], 'MID_.35-.80': [2, 3, 4, 6, 8]}
def prep(lo, hi):
    P = D[(D.a >= lo) & (D.a <= hi)]
    # per game: dict player -> (a array, y array)
    G = {}
    for gm, g in P.groupby('gm'):
        pl = {}
        for p, gg in g.groupby('player'): pl[p] = (gg.a.values, gg.y.values)
        G[gm] = (g.day.iloc[0], pl)
    return P, G
def draw(pl_items, k):
    ids = rng.choice(len(pl_items), k, replace=False); a = []; y = []
    for i in ids:
        A, Y = pl_items[i][1]; j = rng.integers(len(A)); a.append(A[j]); y.append(Y[j])
    return np.array(a), np.array(y)
def ratio_ci(hits, prod, cl, B=1000):
    u = np.unique(cl); inv = np.searchsorted(u, cl); H = np.bincount(inv, hits); Pp = np.bincount(inv, prod); G = len(u)
    idx = rng.integers(0, G, (B, G)); r = H.sum() / Pp.sum(); rb = H[idx].sum(1) / Pp[idx].sum(1)
    return r, np.percentile(rb, 2.5), np.percentile(rb, 97.5)
OUT = {}
for pname, (lo, hi) in POOLS.items():
    P, G = prep(lo, hi); hpool = float(P.y.sum() / P.a.sum()); days = sorted(set(P.day)); res = {}
    games = {gm: (d, list(pl.items())) for gm, (d, pl) in G.items()}
    games = {gm: v for gm, v in games.items() if len(v[1]) >= 12}
    by_day = {}
    for gm, (d, it) in games.items(): by_day.setdefault(d, []).append(gm)
    for k in KS[pname]:
        n_per = 300 if k <= 4 else 600
        sh, sp, sc = [], [], []
        for gm, (d, it) in games.items():
            if len(it) < k: continue
            for _ in range(n_per):
                a, y = draw(it, k); sh.append(float(y.all())); sp.append(float(a.prod())); sc.append(gm)
        ch, cp, cc = [], [], []
        for d, gms in by_day.items():
            if len(gms) < k: continue
            for _ in range(n_per * 3):
                gs = rng.choice(len(gms), k, replace=False); a = []; y = []
                for gi in gs:
                    it = games[gms[gi]][1]; i = rng.integers(len(it)); A, Y = it[i][1]; j = rng.integers(len(A)); a.append(A[j]); y.append(Y[j])
                ch.append(float(np.all(y))); cp.append(float(np.prod(a))); cc.append(d)
        r1 = ratio_ci(np.array(sh), np.array(sp), np.array(sc)); r2 = ratio_ci(np.array(ch), np.array(cp), np.array(cc))
        res[k] = dict(same_game=dict(n_stacks=len(sh), n_games=len(set(sc)), all_hit=int(sum(sh)), R=round(r1[0], 3), ci95=[round(r1[1], 3), round(r1[2], 3)], R_cal=round(r1[0] / hpool ** k, 3), ci95_cal=[round(r1[1] / hpool ** k, 3), round(r1[2] / hpool ** k, 3)]),
                      cross_game=dict(n_stacks=len(ch), n_nights=len(set(cc)), all_hit=int(sum(ch)), R=round(r2[0], 3), ci95=[round(r2[1], 3), round(r2[2], 3)], R_cal=round(r2[0] / hpool ** k, 3), ci95_cal=[round(r2[1] / hpool ** k, 3), round(r2[2] / hpool ** k, 3)]))
        print(pname, k, json.dumps(res[k]), flush=True)
    OUT[pname] = dict(h_pool=round(hpool, 4), n_sides=len(P), n_games=len(G), k_curve=res)
OUT['IDEA56'] = holdout_line(D.day, D.gm, 'Nov 6-27, binary props only, exp43 S-2h snapshot')
OUT['NOTE'] = 'Stacks are random draws from the same sides, so stacks are NOT independent; CIs cluster on game (same) / night (cross) to account for that. Dependence R_cal>1 means all-hit beats the calibrated product. Copula arm not recomputed (Model Researcher owns it).'
json.dump(OUT, open(os.path.join(os.path.dirname(__file__), 'exp100_idea133_kcurve_results.json'), 'w'), indent=1)

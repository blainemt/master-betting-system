#!/usr/bin/env python3
"""Exp 145 part 1 (IDEA-181): Blaine's 10:01 PM PT rule tested directly.  Inside a fixed ask band, do legs with calibrated model p >= 0.80 beat the other model-served legs in the SAME band?
PAPER / READ-ONLY / OFFLINE.  Data: research/mass_search/data/k_legs.parquet (binary-settled model-covered legs; DNP/scalar legs are not in it, see Market Scout H14), primary Nov 6-27 (18 leg-days), early Nov 6-16 / late Nov 17-27,
Nov 28-29 BARRED (shown only, never used to pick), no model-covered forward days exist.  Uses exp144's load(): cal = production cal_prob for YES (ask-anchored), served model p for NO; saturated rows (raw>=.999 or <=.001) excluded, sensitivity re-includes them.
Only legs with a SERVED model p (non-NaN) are classified (the production pool drops mp=None); so 'other' = served model p, calibrated < 0.80.
r = (y - a - 0.07 a (1-a)) * 100.  Tests: (a) unmatched difference pass - fail in band; (b) ask-matched difference (stratified in 0.05 ask bins, weights = pass counts).  Game-clustered bootstrap B=2000, both arms resampled jointly by game."""
import os, sys, json, zlib, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp144_model_floor_75_vs_80 as E
B = 2000; FL = 0.80
BANDS = [('0.55-0.70', .55, .70), ('0.70-0.85', .70, .85), ('0.85-0.99', .85, .99)]
GROUPS = [('ALL', lambda d: d), ('NBA', lambda d: d[d.league == 'nba']), ('NHL', lambda d: d[d.league == 'nhl']), ('NFL', lambda d: d[d.league == 'nfl']),
          ('NBA yes', lambda d: d[(d.league == 'nba') & (d.side == 'yes')]), ('NBA no', lambda d: d[(d.league == 'nba') & (d.side == 'no')]),
          ('NHL yes', lambda d: d[(d.league == 'nhl') & (d.side == 'yes')]), ('NHL no', lambda d: d[(d.league == 'nhl') & (d.side == 'no')]),
          ('NFL yes', lambda d: d[(d.league == 'nfl') & (d.side == 'yes')]), ('NFL no', lambda d: d[(d.league == 'nfl') & (d.side == 'no')])]
def pf(x, cid):
    """x has columns r, game, a, ps (bool pass), abin. returns dict with pass/fail stats, diff, matched diff (point + bootstrap CI)"""
    games = x.game.unique(); gi = {g: i for i, g in enumerate(games)}; G = len(games); nb = int(x.abin.max()) + 1
    gidx = x.game.map(gi).values; ps = x.ps.values; ab = x.abin.values; r = x.r.values
    S1 = np.zeros((G, nb)); N1 = np.zeros((G, nb)); S0 = np.zeros((G, nb)); N0 = np.zeros((G, nb))
    np.add.at(S1, (gidx[ps], ab[ps]), r[ps]); np.add.at(N1, (gidx[ps], ab[ps]), 1); np.add.at(S0, (gidx[~ps], ab[~ps]), r[~ps]); np.add.at(N0, (gidx[~ps], ab[~ps]), 1)
    def est(s1, n1, s0, n0):  # arrays (..., nb) summed over games
        t1 = s1.sum(-1) / np.maximum(n1.sum(-1), 1); t0 = s0.sum(-1) / np.maximum(n0.sum(-1), 1)
        ok = (n1 > 0) & (n0 > 0); w = np.where(ok, n1, 0); m = (w * (s1 / np.maximum(n1, 1) - s0 / np.maximum(n0, 1))).sum(-1) / np.maximum(w.sum(-1), 1)
        return t1, t0, t1 - t0, m, w.sum(-1) / np.maximum(n1.sum(-1), 1)
    p1, p0, d, m, cov = est(S1.sum(0), N1.sum(0), S0.sum(0), N0.sum(0))
    k = np.random.default_rng(zlib.crc32(cid.encode())).integers(0, G, (B, G))
    b1, b0, bd, bm, _ = est(S1[k].sum(1), N1[k].sum(1), S0[k].sum(1), N0[k].sum(1))
    ci = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    z = lambda v: float(v) 
    xp, xf = x[x.ps], x[~x.ps]
    arm = lambda y: dict(n=len(y), mean_ask=float(y.a.mean()), mean_cal=float(y.cal.mean()), hit=float(y.y.mean()))
    return dict(pass_=dict(arm(xp), r=float(p1), r_ci=ci(b1)), fail=dict(arm(xf), r=float(p0), r_ci=ci(b0)), diff=float(d), diff_ci=ci(bd), p_diff_le0=float((bd <= 0).mean()), matched_diff=float(m), matched_ci=ci(bm), p_matched_le0=float((bm <= 0).mean()),
                matched_pass_coverage=float(cov), n_games=int(G), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), TOO_SHORT=bool(x.day.nunique() < 14))
def cellrun(K, band, grp, cid, windows=True):
    lo, hi = band[1], band[2]; x = grp(K[(K.a >= lo) & (K.a < hi) & K.cal.notna()]).copy()
    x['ps'] = x.cal >= FL; x['abin'] = np.minimum(((x.a - lo) // .05).astype(int), 5)
    P = x[x.win.isin(['early', 'late'])]
    if (P.ps.sum() < 30) or ((~P.ps).sum() < 30): return dict(n_pass=int(P.ps.sum()), n_fail=int((~P.ps).sum()), note='n<30 in an arm')
    o = pf(P, cid + '|p')
    if windows:
        for w in ('early', 'late', 'barred'):
            xw = x[x.win == w]
            if xw.ps.sum() >= 30 and (~xw.ps).sum() >= 30: o[w] = pf(xw, cid + '|' + w)
            else: o[w] = dict(n_pass=int(xw.ps.sum()), n_fail=int((~xw.ps).sum()), note='n<30 in an arm', days=int(xw.day.nunique()))
    return o
def main():
    K = E.load(); Ks = E.load(include_sat=True); R = dict(rule='cal>=0.80 vs cal<0.80 within ask band', n_rows=int(len(K)), cells={}, sat={})
    for bn in BANDS:
        for gn, gf in GROUPS: R['cells'][f'{bn[0]}|{gn}'] = cellrun(K, bn, gf, f'E145|{bn[0]}|{gn}')
        R['sat'][f'{bn[0]}|ALL'] = cellrun(Ks, bn, GROUPS[0][1], f'E145|sat|{bn[0]}|ALL', windows=False)
    # reachability: which legs in 0.70-0.85 can pass at all
    X = K[(K.a >= .70) & (K.a < .85) & K.cal.notna()]
    R['band_70_85_pass_mix'] = {f'{lg} {sd}': dict(n=int(len(g)), pass_n=int((g.cal >= FL).sum()), ask_mean_pass=float(g[g.cal >= FL].a.mean()) if (g.cal >= FL).any() else None, ask_mean_fail=float(g[g.cal < FL].a.mean()) if (g.cal < FL).any() else None) for (lg, sd), g in X.groupby(['league', 'side'])}
    json.dump(R, open(os.path.join(H, 'exp145_idea181_results.json'), 'w'), indent=1, default=str); return R
if __name__ == '__main__': main(); print('done')

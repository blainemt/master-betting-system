#!/usr/bin/env python3
"""Exp 143 part A1 (IDEA-2026-12-02-178): cost per unit of payout for every family x side x ask band in the standing grid's OWN data.
PAPER / READ-ONLY / EXPLORATORY.  No RFQ, no order, no DB write.
  cost_per_logmult = -ln(1 + r/100) / ln(1/ask)      r = fee-adjusted cents per $1 leg, ask = cell mean ask
  (value lost per unit of ln(multiplier) a leg contributes; r<0 -> positive cost; r>0 -> negative cost = a gain)
  cost_nofee uses r + mean leg fee (0.07 a (1-a))*100, i.e. what the leg costs when the ticket pays ONE combo fee on the product instead of per-leg fees.
Universes: U1 (public S-2h candle, props) , U1-periods (halves/quarters/periods), U2 (k_legs, model-covered, saturated rows excluded). U3 (5 nights) is below n_days>=14 and is listed as excluded.
Window: primary = EARLY+LATE Nov 6-27.  Barred Nov 28-29 and forward Nov 30+ are SHOWN ONLY (not used).  Filter: n_days>=14 and n>=30 on the primary window.
CI: game-clustered bootstrap B=2000 (resample games, recompute r and mean ask each draw, so the cost CI includes ask noise)."""
import os, sys, json, math, zlib, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import leg_selection_grid as G
B = 2000
BANDS = [('0.05-0.30', .05, .30), ('0.30-0.50', .30, .50), ('0.50-0.65', .50, .65), ('0.65-0.85', .65, .85), ('0.85-0.99', .85, .9901)]
def cell_stats(x, cid):
    g = x.groupby('gm'); s = g.r.sum().values; na = g.a.sum().values; n = g.size().values.astype(float)
    N = n.sum(); r = s.sum() / N; a = na.sum() / N
    fee = float((0.07 * x.a * (1 - x.a)).mean() * 100)
    rng = np.random.default_rng(zlib.crc32(cid.encode())); k = rng.integers(0, len(s), (B, len(s)))
    rb = s[k].sum(1) / n[k].sum(1); ab = na[k].sum(1) / n[k].sum(1)
    cost = lambda r_, a_: -np.log1p(r_ / 100) / np.log(1 / a_)
    cb = cost(rb, ab); cbn = cost(rb + fee, ab)
    rr, z = G.cl_z(s, n)
    return dict(n=int(N), n_games=len(s), n_days=int(x.day.nunique()), hit=float(x.y.mean()), ask=float(a), r=float(r), r_lo=float(np.percentile(rb, 2.5)), r_hi=float(np.percentile(rb, 97.5)),
                cost=float(cost(r, a)), cost_lo=float(np.percentile(cb, 2.5)), cost_hi=float(np.percentile(cb, 97.5)), leg_fee_pts=fee, cost_nofee=float(cost(r + fee, a)),
                cost_nofee_lo=float(np.percentile(cbn, 2.5)), cost_nofee_hi=float(np.percentile(cbn, 97.5)), z=None if z != z else float(z), p_one_sided=None if z != z else float(G.norm_sf(z)))
def extra(x):
    o = {}
    for w in ('barred', 'forward'):
        y = x[x.win == w]; o[w + '_n'] = int(len(y)); o[w + '_r'] = float(y.r.mean()) if len(y) else None; o[w + '_days'] = int(y.day.nunique()) if len(y) else 0
    for w in ('early', 'late'):
        y = x[x.win == w]; o[w + '_r'] = float(y.r.mean()) if len(y) else None
    return o
def main():
    U1, fp = G.load_u1(); U2 = G.load_u2(); U2 = U2[~U2.sat]
    rows = []
    for name, D, key in (('U1', U1[U1.blk == 'props'], 'fam'), ('U1-periods', U1[U1.blk == 'period'], 'fam'), ('U2', U2, 'fam')):
        D = D[D.win.isin(['early', 'late'])] if False else D
        for (lg, fam, side), d in D.groupby(['lg', key, 'side']):
            for bn, lo, hi in BANDS:
                x = d[(d.a >= lo) & (d.a < hi)]
                p = x[x.win.isin(['early', 'late'])]
                if len(p) < 30 or p.day.nunique() < 14: continue
                cid = f'C143|{name}|{lg}|{fam}|{side}|{bn}'
                o = dict(cell=cid, src=name, league=lg, fam=fam, side=side, band=bn, **cell_stats(p, cid), **extra(x)); rows.append(o)
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(H, 'exp143_idea178_cost_table.csv'), index=False)
    print('cells', len(T), 'by src', T.src.value_counts().to_dict())
    return T, U1, U2
if __name__ == '__main__':
    T, U1, U2 = main()

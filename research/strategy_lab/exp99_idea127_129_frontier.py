#!/usr/bin/env python3
"""Exp 99 (IDEA-127 payout-per-leg frontier + IDEA-129 NHL cell multiple-comparison), SL-3 follow-up Dec 1 2026 ~8:30 PM PT.  PAPER / READ-ONLY.
Data: exp43_cache (read-only, not committed) -> lpe2_load.py: NBA+NHL prop sides at the S-2h hourly candle, both sides of every rung, scalar legs at settlement value.
Windows: PRIMARY Nov 6-27 (event dates); Nov 28-29 BARRED (shown apart, never used); Nov 30 ONE-LOOK holdout (shown apart).
h = sum(y)/sum(a) per band (ratio of sums); game-clustered bootstrap B=2000 (games = lg:event segment).  Ticket EV at PCT=1: h^n / (1 + 0.07(1-p0)), p0 = abar^n."""
import os, sys, json, math, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *; import lpe2_load
D = lpe2_load.load()
EDGES = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.20), (0.20, 0.35), (0.35, 0.50), (0.50, 0.65), (0.65, 0.80), (0.80, 0.87), (0.87, 0.93), (0.93, 0.995)]
def band_of(a):
    for lo, hi in EDGES:
        if lo <= a < hi: return f'{lo:.2f}-{min(hi, 0.99):.2f}'
    return 'ge.995'
D['band'] = D.a.map(band_of)
D = D[D.band != 'ge.995']
def win(d): return 'barred_nov28_29' if d in ('2026-11-28', '2026-11-29') else ('one_look_nov30' if d == '2026-11-30' else 'primary_nov06_27')
D['win'] = D.day.map(win)
rng = np.random.default_rng(2000)
def hstat(sub, B=2000):
    g = sub.groupby('gm').agg(y=('y', 'sum'), a=('a', 'sum'), n=('y', 'size'))
    Y, A, N = g.y.values, g.a.values, g.n.values; G = len(g)
    h = Y.sum() / A.sum()
    idx = rng.integers(0, G, (B, G)); hb = Y[idx].sum(1) / A[idx].sum(1)
    return dict(n=int(N.sum()), n_games=int(G), mean_ask=round(float(A.sum() / N.sum()), 4), hit=round(float(Y.sum() / N.sum()), 4), h=round(float(h), 4), h_ci95=[round(float(np.percentile(hb, 2.5)), 4), round(float(np.percentile(hb, 97.5)), 4)],
                _h=float(h), _lo=float(np.percentile(hb, 2.5)), _hi=float(np.percentile(hb, 97.5)), _abar=float(A.sum() / N.sum()), _se=float(hb.std()),
                **{k: v for k, v in holdout_line(list(sub.day), None, '').items() if k not in ('label', 'n_games')})
def ev_ticket(h, abar, M=100, pct=1.0):
    n = math.log(1.07 * M) / (-math.log(abar)); nn = max(1, round(n)); p0 = abar ** nn
    return nn, (h ** nn) * pct / (1 + 0.07 * (1 - p0))
OUT = {'n_sides_primary': int(((D.win == 'primary_nov06_27')).sum())}
PRI = D[D.win == 'primary_nov06_27']
print('primary', len(PRI), PRI.gm.nunique(), PRI.day.nunique())
# ---- IDEA-127 band table, with/without spread<=0.02, halves, barred, one-look
bands = [f'{lo:.2f}-{min(hi, 0.99):.2f}' for lo, hi in EDGES]
T127 = {}
for variant, flt in (('all_spreads', lambda x: x), ('spread_le_0.02', lambda x: x[x.spread <= 0.02 + 1e-9])):
    for b in bands:
        sub = flt(PRI[PRI.band == b])
        if len(sub) < 200: continue
        r = hstat(sub); nn, ev = ev_ticket(r['_h'], r['_abar']); nl, evlo = ev_ticket(r['_lo'], r['_abar']); nh, evhi = ev_ticket(r['_hi'], r['_abar'])
        r.update(legs_for_100x=nn, ev100_pct1=round(ev, 3), ev100_ci95=[round(evlo, 3), round(evhi, 3)])
        # halves
        for nm, lo_, hi_ in (('nov06_16', '2026-11-06', '2026-11-16'), ('nov17_27', '2026-11-17', '2026-11-27')):
            s2 = sub[(sub.day >= lo_) & (sub.day <= hi_)]
            if len(s2) >= 100: h2 = hstat(s2, B=500); r[f'h_{nm}'] = h2['h']; r[f'ev100_{nm}'] = round(ev_ticket(h2['_h'], h2['_abar'])[1], 3)
        # n* to reach EV=1 at PCT=1 if h>1
        r['breakeven_legs_if_h_gt_1'] = round(math.log(1.07) / math.log(r['_h']), 1) if r['_h'] > 1 else None
        for k in [k for k in r if k.startswith('_')]: del r[k]
        T127[f'{variant}|{b}'] = r
OUT['IDEA127_band_table'] = T127
OTHER = {}
for w in ('one_look_nov30', 'barred_nov28_29'):
    for b in ('0.93-0.99', '0.87-0.93', '0.65-0.80', '0.50-0.65', '0.35-0.50', '0.20-0.35'):
        sub = D[(D.win == w) & (D.band == b)]
        if len(sub) >= 100:
            r = hstat(sub, B=500); r.pop('_h'); [r.pop(k) for k in list(r) if k.startswith('_')]; OTHER[f'{w}|{b}'] = r
OUT['IDEA127_other_windows'] = OTHER
# pooled h to test the "ordering .35-.50 > .50-.65 > chalk" claim: paired game-cluster difference
def diff_ci(b1, b2, B=2000):
    g1 = PRI[PRI.band == b1].groupby('gm').agg(y=('y', 'sum'), a=('a', 'sum')); g2 = PRI[PRI.band == b2].groupby('gm').agg(y=('y', 'sum'), a=('a', 'sum'))
    gm = sorted(set(g1.index) & set(g2.index)); g1, g2 = g1.loc[gm], g2.loc[gm]; G = len(gm); idx = rng.integers(0, G, (B, G))
    d = g1.y.values.sum() / g1.a.values.sum() - g2.y.values.sum() / g2.a.values.sum()
    db = g1.y.values[idx].sum(1) / g1.a.values[idx].sum(1) - g2.y.values[idx].sum(1) / g2.a.values[idx].sum(1)
    return round(float(d), 4), [round(float(np.percentile(db, 2.5)), 4), round(float(np.percentile(db, 97.5)), 4)]
OUT['IDEA127_h_differences'] = {'0.35-0.50 minus 0.50-0.65': diff_ci('0.35-0.50', '0.50-0.65'), '0.35-0.50 minus 0.93-0.99': diff_ci('0.35-0.50', '0.93-0.99'), '0.65-0.80 minus 0.93-0.99': diff_ci('0.65-0.80', '0.93-0.99')}
# ---- can ANY band reach EV 1.0 at ANY leg count? scan n=1..150, PCT=1 and measured PCT ladder
PCTL = lambda n: 0.96 if n <= 10 else 0.66 if n <= 25 else 0.55 if n <= 39 else 0.30   # Exp 94 ex-barred medians (raw), labeled approximate
scan = {}
for b in bands:
    sub = PRI[PRI.band == b]
    if len(sub) < 200: continue
    r = hstat(sub, B=1000)
    best = max(((n, (r['_hi'] ** n) / (1 + 0.07 * (1 - r['_abar'] ** n))) for n in range(1, 41)), key=lambda t: t[1])
    best_hat = max(((n, (r['_h'] ** n) / (1 + 0.07 * (1 - r['_abar'] ** n))) for n in range(1, 41)), key=lambda t: t[1])
    best_pct = max(((n, (r['_hi'] ** n) * PCTL(n) / (1 + 0.07 * (1 - r['_abar'] ** n))) for n in range(1, 41)), key=lambda t: t[1])
    scan[b] = dict(h=r['h'], h_ci95=r['h_ci95'], best_ev_at_h_hat_PCT1=[best_hat[0], round(best_hat[1], 3)], best_ev_at_h_UPPER95_PCT1=[best[0], round(best[1], 3)], best_ev_at_h_UPPER95_with_measured_PCT=[best_pct[0], round(best_pct[1], 3)],
                   any_ev_ge_1_at_hat=bool(best_hat[1] >= 1), any_ev_ge_1_at_upper_PCT1=bool(best[1] >= 1), any_ev_ge_1_at_upper_with_PCT=bool(best_pct[1] >= 1))
OUT['IDEA127_scan_any_leg_count'] = scan
# ---- Exp 91 rerun with per-band h
import exp91_idea124_bold_play as e91
sims = []
START = e91.PRIMARY_START
for b in ('0.93-0.99', '0.87-0.93', '0.65-0.80', '0.50-0.65', '0.35-0.50', '0.20-0.35'):
    sub = PRI[PRI.band == b]; r = hstat(sub, B=1000)
    for sname, k, M, _ in e91.SHAPES:
        n = e91.n_legs(M, r['_abar'])
        for hk, h in (('h_lo', r['_lo']), ('h_hat', r['_h']), ('h_hi', r['_hi'])):
            s = e91.simulate(START, k, M, n, h, npath=40000, horizon=3650, seed=127)
            sims.append(dict(band=b, shape=sname, M=M, n_legs=n, h_key=hk, h=round(h, 4), win_prob_per_ticket=round(s['p'], 6), ticket_ev_ratio=round(s['p'] * M, 4), P100=round(s['P100'], 4), se100=round(s['se100'], 4), P100_365=round(s['P100_365'], 4)))
# 5-leg ask 0.42 arm (the IDEA's shape): n=5, abar from the 0.35-0.50 band
sub = PRI[PRI.band == '0.35-0.50']; r = hstat(sub, B=1000)
for nlegs in (5, 6):
    M = r['_abar'] ** -nlegs
    for hk, h in (('h_lo', r['_lo']), ('h_hat', r['_h']), ('h_hi', r['_hi'])):
        s = e91.simulate(START, 1, M, nlegs, h, npath=40000, horizon=3650, seed=127)
        sims.append(dict(band='0.35-0.50(5/6-leg arm)', shape=f'1x{M:.0f}x', M=round(M, 1), n_legs=nlegs, h_key=hk, h=round(h, 4), win_prob_per_ticket=round(s['p'], 6), ticket_ev_ratio=round(s['p'] * M, 4), P100=round(s['P100'], 4), se100=round(s['se100'], 4), P100_365=round(s['P100_365'], 4)))
OUT['IDEA127_exp91_rerun_per_band_h'] = sims
OUT['IDEA127_exp91_reference'] = 'Exp 91 used pooled h=0.9841 [0.9792,0.9890] from the 0.87-0.99 cells; start = true bankroll <redacted>, $3 floor, $1 tickets, 40k paths here (200k there)'
# ---- IDEA-129: NHL cells, 22 league x band cells, multiple-comparison correction
from math import erf, sqrt
def phi(z): return 0.5 * (1 + erf(z / sqrt(2)))
cells = []
for lg in ('nhl', 'nba'):
    for b in bands:
        sub = PRI[(PRI.lg == lg) & (PRI.band == b)]
        if len(sub) < 150: continue
        r = hstat(sub, B=4000); cells.append(dict(league=lg, band=b, **{k: r[k] for k in ('n', 'n_games', 'mean_ask', 'hit', 'h', 'h_ci95')}, _h=r['_h'], _se=r['_se']))
m = len(cells)
from statistics import NormalDist
nd = NormalDist(); zb = nd.inv_cdf(1 - 0.05 / (2 * m))
for c in cells:
    z = (c['_h'] - 1) / c['_se']; p = 2 * (1 - nd.cdf(abs(z)))
    c['z_vs_1'] = round(z, 2); c['p_raw'] = round(p, 4); c['p_bonferroni'] = round(min(1, p * m), 4)
    c['bonf_ci95'] = [round(c['_h'] - zb * c['_se'], 4), round(c['_h'] + zb * c['_se'], 4)]
    c['promising_lower_ge_1.013_after_correction'] = bool(c['bonf_ci95'][0] >= 1.013)
    c['unadj_lower_ge_1.013'] = bool(c['h_ci95'][0] >= 1.013)
    del c['_h'], c['_se']
# Holm
order = sorted(range(len(cells)), key=lambda i: cells[i]['p_raw']); holm = {}
for rank, i in enumerate(order): holm[i] = min(1, cells[i]['p_raw'] * (m - rank))
for i, c in enumerate(cells): c['p_holm'] = round(max(holm[j] for j in order[:order.index(i) + 1]), 4)
OUT['IDEA129_cells'] = dict(n_cells=m, bonferroni_z=round(zb, 3), cells=cells,
    any_cell_h_gt_1_p_bonf_lt_005=[f"{c['league']} {c['band']}" for c in cells if c['h'] > 1 and c['p_bonferroni'] < 0.05], any_promising=[f"{c['league']} {c['band']}" for c in cells if c['promising_lower_ge_1.013_after_correction']])
NH = [c for c in cells if c['league'] == 'nhl' and c['band'] in ('0.35-0.50', '0.65-0.80')]
OUT['IDEA129_claimed_cells'] = NH
# Nov 30 one look on those two NHL cells (descriptive)
for b in ('0.35-0.50', '0.65-0.80'):
    sub = D[(D.win == 'one_look_nov30') & (D.lg == 'nhl') & (D.band == b)]
    if len(sub) >= 30: r = hstat(sub, B=500); OUT[f'IDEA129_nov30_one_look|nhl|{b}'] = {k: r[k] for k in ('n', 'n_games', 'h', 'h_ci95', 'date_min', 'date_max', 'n_days', 'too_short')}
json.dump(OUT, open(os.path.join(os.path.dirname(__file__), 'exp99_idea127_129_results.json'), 'w'), indent=1)
for k in ('IDEA127_h_differences',): print(k, OUT[k])
for k, v in T127.items(): print(k, json.dumps(v))
for b, v in scan.items(): print('SCAN', b, json.dumps(v))
for c in cells: print('CELL', json.dumps(c))
print(OUT['IDEA129_cells']['any_cell_h_gt_1_p_bonf_lt_005'], OUT['IDEA129_cells']['any_promising'])
for k in OUT:
    if k.startswith('IDEA129_nov30'): print(k, OUT[k])

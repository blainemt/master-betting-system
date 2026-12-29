#!/usr/bin/env python3
"""Exp 109 (IDEA-2026-12-02-149): Blaine's '~30 legs of ~75%' for 50/100/250x+.  Which SHAPE keeps the most payout per $1 at ~100x / ~250x posted?  PAPER / READ-ONLY, EXPLORATORY.
EV per $1 = PCT_after_fee(cell) x h^n.  PCT_after_fee = quoted payout / posted payout with the maker fee already divided out (Exp 94 `fee_adj_pct`, i.e. median_pct_after_fee definition; the 7% fee is NOT applied again).
h = per-leg hit/ask haircut: reference = Exp 87 pool h=.9841 [.9792,.9890] (as asked); sensitivity = Exp 99 per-ask-band h (props, Nov 6-27).
PCT cells are rebuilt from the same rounds Exp 94 uses (market_scout rounds_dataset.json + lpe_rfq_dataset.json c1 rounds): primary window = rounds dated Nov 6-27 (earliest actual round Nov 11),
'post' = Nov 30-Dec 1 (one-look), 'barred' = Nov 28-29 shown apart and NEVER used for the headline.  CI = day-clustered bootstrap of the cell median x h normal(se from CI) -> MC, B=20000.
Does not touch exp94/exp99 files; no RFQ; no live DB."""
import os, sys, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); from lpe_common import holdout_line
rng = np.random.default_rng(149); OUT = {}
# ---------- A. arithmetic
OUT['A_arithmetic'] = {'0.75^16 -> payout x': round(0.75 ** -16, 1), '0.75^30 -> payout x': round(0.75 ** -30, 1), '0.75^19 -> x': round(0.75 ** -19, 1), '0.75^20 -> x': round(0.75 ** -20, 1),
    'legs_for_100x_by_ask': {f'{a}': round(math.log(100) / -math.log(a), 2) for a in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.75, 0.85)},
    'legs_for_250x_by_ask': {f'{a}': round(math.log(250) / -math.log(a), 2) for a in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.75, 0.85)},
    'ask_needed_for_30_legs': {'100x': round(100 ** (-1 / 30), 3), '250x': round(250 ** (-1 / 30), 3)}}
# ---------- B. PCT rounds
D = json.load(open(os.path.join(H, 'lpe_rfq_dataset.json'))); MS = json.load(open(os.path.join(H, '..', 'market_scout/large_parlay/rounds_dataset.json')))
rows = [dict(n=r['n'], posted=r['posted'], pct=r['pct'], day=r['day']) for r in MS]; seen = {r['rfq'] for r in MS}
for r in D:
    if r['rfq'] in seen or r['src'].startswith('requote_log'): continue
    rows.append(dict(n=r['n_legs'], posted=r['posted'], pct=max(r['ratios']), day=r['date']))
A = pd.DataFrame(rows); A = A[A.posted > 0].copy()
A['fa'] = [p / (1 + 0.07 * (1 - 1 / (m * p))) for p, m in zip(A.pct, A.posted)]
A['geo'] = A.posted ** (-1 / A.n)
A['win'] = A.day.map(lambda d: 'barred_nov28_29' if d in ('2026-11-28', '2026-11-29') else 'pre_nov06' if d < '2026-11-06' else 'one_look_nov30_dec01' if d >= '2026-11-30' else 'primary_nov06_27')
OUT['B_rounds'] = {w: dict(n=int(len(g)), **{k: v for k, v in holdout_line(list(g.day), None, '').items() if k not in ('label', 'n_games')}) for w, g in A.groupby('win')}
USE = A[A.win.isin(['primary_nov06_27', 'one_look_nov30_dec01'])]   # headline pool = ex-barred (primary + one-look), pooled because cells are tiny
OUT['B_headline_pool'] = dict(n=int(len(USE)), **{k: v for k, v in holdout_line(list(USE.day), None, 'ex-barred').items() if k != 'label'}, note='n_games not recorded for all rounds')
def cell_stat(S, B=4000):
    if len(S) == 0: return None
    v = S.fa.values; days = S.day.values; ud = sorted(set(days)); meds = []
    for _ in range(B):
        pick = rng.integers(0, len(ud), len(ud)); idx = np.concatenate([np.where(days == ud[i])[0] for i in pick]); meds.append(np.median(v[idx]))
    return dict(n=int(len(S)), n_days=len(ud), median=round(float(np.median(v)), 3), min=round(float(v.min()), 3), max=round(float(v.max()), 3), ci95_day_bootstrap=[round(float(x), 3) for x in np.percentile(meds, [2.5, 97.5])],
                _draws=np.array(meds))
def pb(lo, hi): return (USE.posted >= lo) & (USE.posted < hi)
CELLS = {}
CELLS['P1_payout|50-150x'] = cell_stat(USE[pb(50, 150)]); CELLS['P1_payout|150-500x'] = cell_stat(USE[pb(150, 500)]); CELLS['P1_payout|500-1000x'] = cell_stat(USE[pb(500, 1000)])
CELLS['P1_payout|1000-2500x'] = cell_stat(USE[pb(1000, 2500)]); CELLS['P1_payout|2500x+'] = cell_stat(USE[pb(2500, 1e30)])
for lab, lo, hi in (('50-150x', 50, 150), ('150-500x', 150, 500)):
    for nl, nlo, nhi in (('n<=12', 1, 13), ('n13-20', 13, 21), ('n21+', 21, 999)):
        CELLS[f'P2_2D|{lab}|{nl}'] = cell_stat(USE[pb(lo, hi) & (USE.n >= nlo) & (USE.n < nhi)])
for nl, nlo, nhi in (('n<=10', 1, 11), ('n11-25', 11, 26), ('n26-39', 26, 40), ('n40+', 40, 999)):
    CELLS[f'P3_legcount|{nl}'] = cell_stat(USE[(USE.n >= nlo) & (USE.n < nhi)])
OUT['B_pct_cells_after_fee'] = {k: ({x: y for x, y in v.items() if x != '_draws'} if v else None) for k, v in CELLS.items()}
# barred / all-window comparison of the same payout cells
OUT['B_barred_only_pct_cells'] = {}
Bd = A[A.win == 'barred_nov28_29']
for lab, lo, hi in (('50-150x', 50, 150), ('150-500x', 150, 500), ('500-1000x', 500, 1000), ('1000-2500x', 1000, 2500), ('2500x+', 2500, 1e30)):
    S = Bd[(Bd.posted >= lo) & (Bd.posted < hi)]
    if len(S): OUT['B_barred_only_pct_cells'][lab] = dict(n=int(len(S)), median=round(float(S.fa.median()), 3), min=round(float(S.fa.min()), 3), max=round(float(S.fa.max()), 3), n_days=int(S.day.nunique()))
# ---------- 30-leg data thinness
T = A[(A.n >= 26) & (A.n <= 34)]
OUT['B_30leg_data'] = dict(rounds_n26_34=int(len(T)), by_window=T.win.value_counts().to_dict(), days=sorted(set(T.day)),
    posted_range=[round(float(T.posted.min()), 1), round(float(T.posted.max()), 1)],
    rounds_n26_34_posted_ge_2500=int((T.posted >= 2500).sum()), rounds_n26_34_geo_ask_0p70_0p80=int(((T.geo >= 0.70) & (T.geo < 0.80)).sum()),
    rounds_n26_34_geo_ask_0p70_0p80_exbarred=int(((T.geo >= 0.70) & (T.geo < 0.80) & (T.win != 'barred_nov28_29')).sum()),
    rounds_n26_34_exbarred=int((T.win != 'barred_nov28_29').sum()),
    rounds_n26_34_posted_100_300_geo_0p80_0p90=int(((T.posted >= 100) & (T.posted < 300) & (T.geo >= 0.80) & (T.geo < 0.90)).sum()),
    median_fa_posted_100_300_n26_34=round(float(T[(T.posted >= 100) & (T.posted < 300)].fa.median()), 3), rounds_posted_100_300_n26_34=int(((T.posted >= 100) & (T.posted < 300)).sum()),
    median_fa_posted_100_300_n26_34_exbarred=round(float(T[(T.posted >= 100) & (T.posted < 300) & (T.win != 'barred_nov28_29')].fa.median()), 3),
    n_rounds_exbarred_posted_100_300_n26_34=int(((T.posted >= 100) & (T.posted < 300) & (T.win != 'barred_nov28_29')).sum()))
# ladder CSV (quote-only, NFL, Dec 1 evening, n_days=1): mixed-band 25-40-leg quotes
L = pd.read_csv(os.path.join(H, '..', 'market_scout/RFQ_LADDER_2026-12-01.csv')); L = L[L.quote_multiple.notna()]
M = L[(L.n_legs >= 25) & (L.leg_ask_median < 0.5)]; Mid = L[(L.n_legs >= 25) & (L.leg_ask_median >= 0.8) & (L.leg_ask_median < 0.93)]
OUT['B_ladder_csv'] = dict(note='NFL quote-only RFQs, one evening (2026-12-01 ~8-8:10 PM PT), n_days=1 TOO SHORT',
    mixed_25_40_legs_posted_ge_1e9=dict(n_rfq=int(len(M)), quote_multiple_min_med_max=[float(M.quote_multiple.min()), float(M.quote_multiple.median()), float(M.quote_multiple.max())], posted_min=float((1 / M.product_leg_asks).min())),
    mid_ask_25_40_legs=[dict(variant=r.variant, n=int(r.n_legs), leg_ask_median=r.leg_ask_median, posted=round(1 / r.product_leg_asks, 1), quote=r.quote_multiple, pct_pre_fee=round(r.quote_multiple * r.product_leg_asks, 3)) for r in Mid.itertuples()])
# ---------- C. EV grid
HREF = (0.9841, 0.9792, 0.9890)
HBAND = {'0.35-0.50': (0.9832, 0.9664, 1.0019), '0.50-0.65': (0.9654, 0.9543, 0.9775), '0.65-0.80': (0.9894, 0.9799, 0.9987), '0.80-0.87': (0.9826, 0.9719, 0.9931)}
def hband(a): return '0.35-0.50' if a < 0.5 else '0.50-0.65' if a < 0.65 else '0.65-0.80' if a < 0.80 else '0.80-0.87'
SHAPES = {100: [('a', 16), ('a', 18), ('a', 20), ('b', 10), ('b', 11), ('b', 12), ('c', 6), ('c', 7), ('c', 8)], 250: [('a', 16), ('a', 19), ('a', 20), ('b', 10), ('b', 11), ('b', 12), ('c', 6), ('c', 7), ('c', 8)]}
def cell_for(M, n, scheme):
    if scheme == 'P1_payout': return CELLS['P1_payout|50-150x' if M < 150 else 'P1_payout|150-500x']
    if scheme == 'P2_2D':
        lab = '50-150x' if M < 150 else '150-500x'; nl = 'n<=12' if n <= 12 else 'n13-20' if n <= 20 else 'n21+'; return CELLS.get(f'P2_2D|{lab}|{nl}')
    if scheme == 'P3_legcount':
        return CELLS['P3_legcount|n<=10' if n <= 10 else 'P3_legcount|n11-25']
def ev_draws(pct_draws, h, lo, hi, n, B=20000):
    se = (hi - lo) / 3.92; hd = rng.normal(h, se, B); pd_ = rng.choice(pct_draws, B); return pd_ * np.clip(hd, 0, 1.02) ** n
def q(x): return [round(float(v), 3) for v in np.percentile(x, [2.5, 97.5])]
GRID = {}
for M_, lst in SHAPES.items():
    for sh, n in lst:
        a = M_ ** (-1 / n)
        for sch in ('P1_payout', 'P2_2D', 'P3_legcount'):
            c = cell_for(M_, n, sch)
            if not c: continue
            for hn, hh in (('h_pool', HREF), ('h_band', HBAND[hband(a)])):
                d = ev_draws(c['_draws'], *hh, n)
                GRID[f'{M_}x|{sh}|n{n}|ask{a:.3f}|{sch}|{hn}'] = dict(shape=sh, n=n, ask=round(a, 3), in_stated_ask_band={'a': 0.70 <= a <= 0.80, 'b': 0.55 <= a <= 0.65, 'c': 0.40 <= a <= 0.50}[sh], pct_cell_median=c['median'], pct_cell_n=c['n'], pct_days=c['n_days'],
                    h=hh[0], h_pow_n=round(hh[0] ** n, 3), EV=round(float(np.median(d)), 3), EV_ci95=q(d), P_EV_gt_1=round(float((d > 1).mean()), 4))
OUT['C_EV_grid'] = GRID
# ---------- D. headline comparisons: centre shapes, paired draws (same PCT draw for all shapes under P1)
CENTER = {100: {'a': 16, 'b': 10, 'c': 6}, 250: {'a': 19, 'b': 11, 'c': 7}}
cmp = {}
for M_, sh in CENTER.items():
    for sch in ('P1_payout', 'P2_2D', 'P3_legcount'):
        for hn in ('h_pool', 'h_band'):
            dd = {}
            for k, n in sh.items():
                a = M_ ** (-1 / n); c = cell_for(M_, n, sch)
                if not c: break
                hh = HREF if hn == 'h_pool' else HBAND[hband(a)]; pdr = c['_draws']; se = (hh[2] - hh[1]) / 3.92
                r2 = np.random.default_rng(149 + n + M_); dd[k] = r2.choice(pdr, 20000) * np.clip(r2.normal(hh[0], se, 20000), 0, 1.02) ** n
            if len(dd) == 3:
                key = f'{M_}x|{sch}|{hn}'
                cmp[key] = {k: dict(EV=round(float(np.median(v)), 3), ci95=q(v)) for k, v in dd.items()}
                cmp[key]['c_minus_a'] = dict(delta=round(float(np.median(dd['c'] - dd['a'])), 3), ci95=q(dd['c'] - dd['a'])); cmp[key]['b_minus_a'] = dict(delta=round(float(np.median(dd['b'] - dd['a'])), 3), ci95=q(dd['b'] - dd['a']))
                cmp[key]['c_minus_b'] = dict(delta=round(float(np.median(dd['c'] - dd['b'])), 3), ci95=q(dd['c'] - dd['b']))
OUT['D_center_shapes'] = cmp
# ---------- E. the 30-leg shapes themselves
E = {}
for lab, n, a, cells, hb in (('30 legs @0.75 (posted 5,600x)', 30, 0.75, ['P1_payout|2500x+', 'P1_payout|1000-2500x'], '0.65-0.80'), ('30 legs @0.85 (posted ~100-250x)', 30, 0.85, ['P1_payout|50-150x', 'P1_payout|150-500x'], '0.80-0.87')):
    for cn in cells:
        c = CELLS[cn]
        if not c: continue
        for hn, hh in (('h_pool', HREF), ('h_band', HBAND[hb])):
            d = ev_draws(c['_draws'], *hh, n); E[f'{lab}|{cn}|{hn}'] = dict(posted=round(a ** -n, 1), pct_median=c['median'], pct_n=c['n'], pct_days=c['n_days'], h_pow_n=round(hh[0] ** n, 3), EV=round(float(np.median(d)), 3), EV_ci95=q(d))
OUT['E_30leg_shapes'] = E
# 30@0.85 direct 2D cell: n 26-34 rounds with posted 100-300
S = A[(A.n >= 26) & (A.n <= 34) & (A.posted >= 100) & (A.posted < 300)]
S1 = S[S.win != 'barred_nov28_29']
OUT['E_30leg_direct_cell_posted_100_300'] = dict(all_windows=cell_stat(S) and {k: v for k, v in cell_stat(S).items() if k != '_draws'}, exbarred=cell_stat(S1) and {k: v for k, v in cell_stat(S1).items() if k != '_draws'})
# ---------- F. diagnostics: why P3 (leg-count) is confounded; best EV anywhere
sm = USE[USE.n <= 10]
OUT['F_P3_confound'] = dict(n_rounds_n_le_10=int(len(sm)), posted_median=round(float(sm.posted.median()), 1), posted_max=round(float(sm.posted.max()), 1), share_posted_lt_50=round(float((sm.posted < 50).mean()), 3),
    n_le10_and_posted_ge_50=int(((USE.n <= 10) & (USE.posted >= 50)).sum()), fa_median_n_le10_posted_ge50=(round(float(USE[(USE.n <= 10) & (USE.posted >= 50)].fa.median()), 3) if ((USE.n <= 10) & (USE.posted >= 50)).any() else None))
best = max(GRID.items(), key=lambda kv: kv[1]['EV_ci95'][1]); OUT['F_max_EV_upper95_any_cell'] = dict(cell=best[0], **{k: best[1][k] for k in ('EV', 'EV_ci95', 'P_EV_gt_1')})
OUT['F_max_P_EV_gt_1_any_cell'] = max(v['P_EV_gt_1'] for v in GRID.values())
json.dump(OUT, open(os.path.join(H, 'exp109_idea149_results.json'), 'w'), indent=1, default=str)
for k in ('A_arithmetic', 'B_rounds', 'B_headline_pool', 'B_pct_cells_after_fee', 'B_barred_only_pct_cells', 'B_30leg_data', 'B_ladder_csv', 'D_center_shapes', 'E_30leg_shapes', 'E_30leg_direct_cell_posted_100_300', 'F_P3_confound', 'F_max_EV_upper95_any_cell', 'F_max_P_EV_gt_1_any_cell'): print(k, json.dumps(OUT[k], default=str)[:6000]); print()

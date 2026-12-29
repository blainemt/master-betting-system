#!/usr/bin/env python3
"""Exp 94 (LARGE_PARLAY_EDGE E1/E2 + SL-3 items a,b,f): ALREADY-CAPTURED RFQ quotes only (no new RFQs).
Sources: lpe_rfq_dataset.json (c1_rfq_quotes + safe_leg_requote_log, graded vs settled legs), research/market_scout/large_parlay/rounds_dataset.json (188 rounds, read-only).
PCT = quoted payout multiple / posted multiple (posted = 1/product of leg asks).  Fee on $1 all-in ~ 7%*(1-p).  Nov 28-29 shown separately and never used to pick rules."""
import os, sys, json, math, collections, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *
H = os.path.dirname(__file__)
D = json.load(open(os.path.join(H, 'lpe_rfq_dataset.json')))
MS = json.load(open(os.path.join(ROOT, 'research/market_scout/large_parlay/rounds_dataset.json')))
def win(day):
    if day in ('2026-11-28', '2026-11-29'): return 'barred_nov28_29'
    if day is None: return 'unk'
    if day < '2026-11-06': return 'pre_nov06'
    return 'train_nov06_20' if day <= '2026-11-20' else 'holdout_nov21_dec01'
OUT = {}
def q(a, p): return float(np.percentile(a, p))
# ---- A. spread across makers (rounds with >=2 quote ratios)
sp = []
for r in D:
    rs = sorted(r['ratios'], reverse=True)
    if len(rs) >= 2 and rs[1] > 0: sp.append(dict(best=rs[0], second=rs[1], med=float(np.median(rs)), n=len(rs), day=r['date'], win=win(r['date'])))
OUT['A_spread_all'] = dict(n=len(sp), best_over_second_median=round(float(np.median([s['best'] / s['second'] for s in sp])), 3),
                           best_over_median_median=round(float(np.median([s['best'] / s['med'] for s in sp])), 3), median_n_quotes=int(np.median([s['n'] for s in sp])),
                           best_ratio_pcts=[round(q([s['best'] for s in sp], p), 3) for p in (5, 25, 50, 75, 95)],
                           share_best_ge_1=round(float(np.mean([s['best'] >= 1 for s in sp])), 4), share_best_ge_1p07=round(float(np.mean([s['best'] >= 1.07 for s in sp])), 4))
for w in ('train_nov06_20', 'holdout_nov21_dec01', 'barred_nov28_29', 'pre_nov06'):
    s2 = [s for s in sp if s['win'] == w]
    if s2: OUT[f'A_spread_{w}'] = dict(n=len(s2), share_best_ge_1=round(float(np.mean([s['best'] >= 1 for s in s2])), 4), best_median=round(float(np.median([s['best'] for s in s2])), 3), days=sorted(set(s['day'] for s in s2))[:1] + sorted(set(s['day'] for s in s2))[-1:])
# ---- B. counterfactual EV at captured quotes (graded rounds, accept best / 2nd / median / ask-product)
def ev_rows(rows, how):
    out = []
    for r in rows:
        rs = sorted(r['ratios'], reverse=True)
        ratio = {'best': rs[0], 'second': rs[1] if len(rs) > 1 else None, 'median': float(np.median(rs)), 'ask_product': 1.0}[how]
        if ratio is None: continue
        qm = r['posted'] * ratio
        if qm <= 1.0001: continue
        p = 1 / qm
        if p >= 1: continue
        fee_ = 0.07 * (1 - p)  # fee per $ of premium
        stake = 1 + fee_ * 1  # premium 1.0 + fee ~ 7%(1-p) of premium
        out.append((r['Y'] * qm * 1.0 / stake - 1, r['date'], r['Y'], p, r))
    return out
G = [r for r in D if r['Y'] is not None and r['posted'] and r['posted'] >= 1.0]
for how in ('best', 'second', 'median', 'ask_product'):
    for w in ('ALL', 'train_nov06_20', 'holdout_nov21_dec01', 'barred_nov28_29', 'pre_nov06'):
        rows = G if w == 'ALL' else [r for r in G if win(r['date']) == w]
        e = ev_rows(rows, how)
        if len(e) < 5: continue
        evs = np.array([x[0] for x in e]); ps = np.array([x[3] for x in e]); wins = int(sum(x[2] for x in e))
        ci = boot_cluster(list(evs), [x[1] for x in e], lambda s: float(np.mean(s)), B=2000)
        # equal-$ per round mean EV
        OUT[f'B_ev|{how}|{w}'] = dict(n_rounds=len(e), wins=wins, expected_wins_if_EV0=round(float(ps.sum()), 3), mean_ev_per_dollar=round(float(evs.mean()), 4), ev_ci95_day_cluster=[round(ci[0], 4), round(ci[1], 4)],
                                       lambda_upper95=round(pb_lambda_upper(ps, wins), 3) if len(e) >= 5 else None,
                                       **{k: v for k, v in holdout_line([x[1] for x in e], None, '').items() if k not in ('label',)})
# ---- C. PCT by leg count and posted payout ladder, window-separated (Market Scout 188 rounds + c1 rounds)
allr = []
for r in MS: allr.append(dict(n=r['n'], posted=r['posted'], pct=r['pct'], day=r['day'], src='market_scout', hr=int(r['ts'][11:13]) if r.get('ts') else None, games=r.get('games')))
seen = set(r['rfq'] for r in MS)
for r in D:
    if r['rfq'] in seen or r['src'].startswith('requote_log'): continue
    allr.append(dict(n=r['n_legs'], posted=r['posted'], pct=max(r['ratios']), day=r['date'], src='c1', hr=None, games=None))
def pbk(p): return '<50x' if p < 50 else '50-150x' if p < 150 else '150-500x' if p < 500 else '500-1000x' if p < 1000 else '1000-2500x' if p < 2500 else '2500x+'
def nbk(n): return '<=10' if n <= 10 else '11-25' if n <= 25 else '26-39' if n <= 39 else '40+'
def fee_adj_pct(pct, posted):
    p = 1 / (posted * pct); return pct / (1 + 0.07 * (1 - p))
for key, fn, name in (('posted', pbk, 'C_pct_by_posted_payout'), ('n', nbk, 'C_pct_by_leg_count')):
    for w in ('train_nov06_20', 'holdout_nov21_dec01', 'barred_nov28_29', 'pre_nov06'):
        for b in sorted(set(fn(r[key]) for r in allr if r['posted'] and win(r['day']) == w)):
            rows = [r for r in allr if r['posted'] and win(r['day']) == w and fn(r[key]) == b]
            if len(rows) < 3: continue
            pct = [r['pct'] for r in rows]; fa = [fee_adj_pct(r['pct'], r['posted']) for r in rows]
            ci = boot_cluster(fa, [r['day'] for r in rows], lambda s: float(np.median(s)), B=1000) if len(set(r['day'] for r in rows)) >= 2 else [None, None]
            OUT[f'{name}|{w}|{b}'] = dict(n=len(rows), days=len(set(r['day'] for r in rows)), median_pct=round(float(np.median(pct)), 3), median_pct_after_fee=round(float(np.median(fa)), 3),
                                          fee_adj_ci95=[None if x is None else round(x, 3) for x in ci], required_joint_lift_vs_askprod=round(float(1 / np.median(fa)), 2), max_pct=round(max(pct), 3))
# ---- D. price bucket (SL-3 a): quoted yes price = 1/(posted*pct)
for w in ('ALL_ex_barred', 'barred_nov28_29'):
    rows = [r for r in allr if r['posted'] and (win(r['day']) != 'barred_nov28_29') == (w == 'ALL_ex_barred')]
    def prb(p): return '<0.5c' if p < .005 else '0.5-2c' if p < .02 else '2-5c' if p < .05 else '5-20c' if p < .2 else '20c+'
    for b in ['<0.5c', '0.5-2c', '2-5c', '5-20c', '20c+']:
        rr = [r for r in rows if prb(1 / (r['posted'] * r['pct'])) == b]
        if len(rr) >= 3:
            fa = [fee_adj_pct(r['pct'], r['posted']) for r in rr]
            OUT[f'D_pct_by_quoted_price|{w}|{b}'] = dict(n=len(rr), median_pct=round(float(np.median([r['pct'] for r in rr])), 3), median_pct_after_fee=round(float(np.median(fa)), 3),
                                                        median_posted=round(float(np.median([r['posted'] for r in rr])), 1), fee_pct_of_premium=round(float(np.median([7 * (1 - 1 / (r['posted'] * r['pct'])) for r in rr])), 2))
# ---- E. hour-of-day (f): only timestamped market-scout rounds, PCT residual vs ln(posted)
ts = [r for r in allr if r['hr'] is not None and r['posted']]
if len(ts) > 20:
    X = np.array([math.log(r['posted']) for r in ts]); Yv = np.array([math.log(max(r['pct'], 1e-3)) for r in ts])
    b = np.polyfit(X, Yv, 1); res = Yv - np.polyval(b, X)
    for blk, (lo, hi) in {'00-06': (0, 6), '06-12': (6, 12), '12-15': (12, 15), '15-18': (15, 18), '18-24': (18, 24)}.items():
        idx = [i for i, r in enumerate(ts) if lo <= r['hr'] < hi]
        if idx:
            days = sorted(set(ts[i]['day'] for i in idx))
            OUT[f'F_hour|{blk}PT'] = dict(n=len(idx), n_days=len(days), days=days, mean_resid_lnPCT_vs_posted=round(float(res[idx].mean()), 3), median_pct=round(float(np.median([ts[i]['pct'] for i in idx])), 3))
    OUT['F_hour_fit'] = dict(slope_lnPCT_per_ln_posted=round(float(b[0]), 3), n=len(ts), note='hour blocks other than 12-18 PT are single-session; no hour effect separable from session (too short)')
json.dump(OUT, open(os.path.join(H, 'exp94_rfq_quotes_results.json'), 'w'), indent=1)
for k, v in OUT.items(): print(k, json.dumps(v))

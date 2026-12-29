#!/usr/bin/env python3
"""Exp 104 part 1 (IDEA-141 reconcile): re-run the Exp 7 stage chains on the SAME 77 tickets, but price each stage with Exp 94 median_pct_after_fee by leg-count bucket
(net stage multiple = PCT_after_fee / prod(asks); fee is inside PCT_after_fee, NOT added again; one-leg stages = single market, fee only).  PAPER / READ-ONLY.
Exp 7 source is exec'd only up to its output dict (nothing from it is written)."""
import os, sys, json, math, statistics
H = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(H, 'exp7_idea26_staged.py')).read(); src = src[:src.index("out = dict(paper_only=True")]
g = {'__file__': os.path.join(H, 'exp7_idea26_staged.py'), '__name__': 'exp7_loader'}; exec(compile(src, 'exp7', 'exec'), g)
tix, exact_windows, feasible_stages, net_mult_exact, boot_median, settle_of, f = (g[k] for k in ('tix', 'exact_windows', 'feasible_stages', 'net_mult_exact', 'boot_median', 'settle_of', 'f'))
e94 = json.load(open(os.path.join(H, 'exp94_rfq_quotes_results.json')))
def nw(b):
    xs = [e94[f'C_pct_by_leg_count|{w}|{b}'] for w in ('train_nov06_20', 'holdout_nov21_dec01')]; n = sum(x['n'] for x in xs); return sum(x['median_pct_after_fee'] * x['n'] for x in xs) / n
PCTV = {'holdout_le10': e94['C_pct_by_leg_count|holdout_nov21_dec01|<=10']['median_pct_after_fee'], 'train_le10_n3': e94['C_pct_by_leg_count|train_nov06_20|<=10']['median_pct_after_fee'], 'pooled_le10': nw('<=10')}
def pct_of(n, le10):
    if n <= 10: return le10
    if n <= 25: return nw('11-25')
    if n <= 39: return nw('26-39')
    return nw('40+')
def stage_mult(gs, le10):
    n = len(gs); Pa = math.prod(l['ask'] for l in gs)
    if n == 1: return 1.0 / (Pa * (1 + 0.07 * (1 - Pa)))
    return max(pct_of(n, le10) / Pa, 1.0)
def chain(groups, le10):
    b = 1.0
    for gs in groups: b *= stage_mult(gs, le10)
    return b
T = []
for t in tix:
    if t['dup_of'] or t['in_game'] or not t['yes_price'] or any(l['ask'] is None or not (0 < l['ask'] < 1) for l in t['legs']): continue
    T.append(t)
rows = []
for t in T:
    L = t['legs']; long_net = net_mult_exact(t['yes_price']); W = exact_windows(L); S, _ = feasible_stages(L)
    r = dict(date=(t['placed_at'] or '')[:10], n_legs=len(L), n_stages=len(S), max_stage=max(len(s) for s in S), long_net=long_net)
    for nm, v in PCTV.items():
        r[f'exact|{nm}'] = chain(W, v) / long_net; r[f'feasible|{nm}'] = chain(S, v) / long_net
    r['singles_ideal'] = chain([[l] for l in sorted(L, key=lambda l: l['game_start'])], 0.9) / long_net
    rows.append(r)
dates = [r['date'] for r in rows]; OUT = dict(n_tickets=len(rows), date_min=min(dates), date_max=max(dates), n_days=len(set(dates)), pct_after_fee_used={k: round(v, 3) for k, v in PCTV.items()}, pct_11_25=round(nw('11-25'), 3), pct_26_39=round(nw('26-39'), 3), pct_40plus=round(nw('40+'), 3))
S_ = {}
for k in [k for k in rows[0] if '|' in k or k == 'singles_ideal']:
    x = [r[k] for r in rows]; S_[k] = dict(median=round(statistics.median(x), 3), ci95_date_cluster=boot_median(x, dates), share_ge_1_5=round(sum(v >= 1.5 for v in x) / len(x), 3), share_gt_1=round(sum(v > 1 for v in x) / len(x), 3))
OUT['staged_over_long_with_exp94_PCT'] = S_
sub = [r for r in rows if r['n_stages'] >= 2]
OUT['feasible_ge2_stages'] = dict(n=len(sub), feasible_holdout_le10=round(statistics.median(r['feasible|holdout_le10'] for r in sub), 3), ci=boot_median([r['feasible|holdout_le10'] for r in sub], [r['date'] for r in sub]))
OUT['tickets_with_all_stages_le10_legs_and_ge2_stages'] = sum(1 for t in T if True and all(len(s) <= 10 for s in feasible_stages(t['legs'])[0]) and len(feasible_stages(t['legs'])[0]) >= 2)
# implied PCT of Exp 7's stage pricing (Exp 6 markup medians + a fee at P ~ 0.2): 1/(m*(1+.07(1-P)))
E6 = g['E6']; imp = {}
for b, rng_ in (('2-4', 3), ('5-7', 6), ('8-12', 10), ('13-20', 16), ('21-40', 30), ('41+', 45)):
    m = E6[b]['median']; imp[b] = dict(markup=m, implied_pct_after_fee_at_P_0_2=round(1 / (m * 1.056), 3), exp94_pct_after_fee_same_legs=round(pct_of(rng_, PCTV['pooled_le10']), 3))
OUT['exp7_pricing_vs_exp94'] = imp
json.dump(OUT, open(os.path.join(H, 'exp104_idea141_roll_reconcile_results.json'), 'w'), indent=1)
print(json.dumps(OUT, indent=1))

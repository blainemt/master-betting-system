#!/usr/bin/env python3
"""Strategy Lab cycle 1 (Nov 28 2026) re-score on the expanded real-ticket leg table. PAPER ONLY, read-only.
Inputs: real_legs_graded.json (re-built by collect_legs.py this cycle), c1_exp1_rerun.json (exp1 re-run on new RFQs).
A) model vs ask vs EXP3 per-sport anchored formula, Brier/log-loss, v1 nights (<= Nov 12) vs NEW nights (Nov 20-27), night-cluster CIs.
B) v1 rules FROZEN (picked on Oct 21-Nov 4 train) scored forward on NEW nights Nov 20-27 (never used in v1); markup 1.00, 1.30 and
   1/0.9365 (empirical median fill ratio for <=10-leg RFQs) and EXP1 regression haircut (capped at 1, so no-op for short tickets); plus whole-grid persistence (Spearman of v1-period ROI vs new-period ROI).
Nov 28 excluded from B (only 31 of ~364 legs settled at run time -> settle-time selection).
"""
import json, os, sys, math, random, collections, itertools, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest as bt
random.seed(20261128)
ROOT = bt.ROOT
OUT = os.path.join(ROOT, 'research/strategy_lab/c1_rescore_results.json')
EPS = 1e-4
NEW = ['2026-11-20', '2026-11-21', '2026-11-22', '2026-11-25', '2026-11-26', '2026-11-27']

def anchored(r):
    p, a, s = r['p'], r['ask'], r['sport']
    if p is None or p >= 0.95: return a
    if s == 'nba': return 0.13 * p + 0.87 * a
    if s == 'nhl': return 0.35 * p + 0.65 * a
    return a

def bri(p, y): return (p - y) ** 2
def lgl(p, y): p = min(max(p, EPS), 1 - EPS); return -(y * math.log(p) + (1 - y) * math.log(1 - p))

def score(rows, reps=4000):
    if not rows: return None
    y = [r['hit'] for r in rows]
    out = dict(n=len(rows), nights=len({r['date'] for r in rows}), hit=round(sum(y) / len(y), 4),
               mean_model=round(statistics.mean(r['p'] for r in rows), 4), mean_ask=round(statistics.mean(r['ask'] for r in rows), 4))
    for name, f in (('model', lambda r: r['p']), ('ask', lambda r: r['ask']), ('anchored', anchored)):
        out[f'brier_{name}'] = round(statistics.mean(bri(f(r), r['hit']) for r in rows), 5)
        out[f'logloss_{name}'] = round(statistics.mean(lgl(f(r), r['hit']) for r in rows), 5)
    g = collections.defaultdict(list)
    for r in rows: g[r['date']].append(r)
    units = list(g.values())
    for name, f in (('model', lambda r: r['p']), ('anchored', anchored)):
        d = lambda rs: statistics.mean(bri(f(r), r['hit']) - bri(r['ask'], r['hit']) for r in rs)
        dl = lambda rs: statistics.mean(lgl(f(r), r['hit']) - lgl(r['ask'], r['hit']) for r in rs)
        vb, vl = [], []
        for _ in range(reps):
            s = [x for _ in units for x in random.choice(units)]
            vb.append(d(s)); vl.append(dl(s))
        vb.sort(); vl.sort()
        out[f'dbrier_{name}_vs_ask'] = round(d(rows), 5); out[f'dbrier_{name}_ci'] = [round(vb[int(.025 * reps)], 5), round(vb[int(.975 * reps) - 1], 5)]
        out[f'dlogloss_{name}_vs_ask'] = round(dl(rows), 5); out[f'dlogloss_{name}_ci'] = [round(vl[int(.025 * reps)], 5), round(vl[int(.975 * reps) - 1], 5)]
    return out

HC = json.load(open(os.path.join(ROOT, 'research/strategy_lab/c1_exp1_rerun.json')))['ratio_regression_log']['coef']
def haircut_ratio(k, posted, opg):
    return min(1.0, math.exp(HC['intercept'] + HC['per_leg'] * k + HC['one_per_game'] * opg + HC['per_log_posted'] * math.log(posted)))

def build(by_date, k, thr, gm, w, mode):
    """mode: 1.0 / 1.3 markup or 'haircut' (price = prod(ask)/modeled fill ratio)"""
    ps = bt.build_parlays(by_date, k, thr, gm, w, 1.0 if mode == 'haircut' else mode)
    if mode == 'haircut':
        for p in ps:
            posted = 1.0 / p['c']; opg = int(p['games'] == p['k'])
            c = min(p['c'] / haircut_ratio(p['k'], posted, opg), 0.999)
            p['c'] = c; p['cost'] = c + bt.FEE_RATE * c * (1 - c)
    return ps

def main():
    L = json.load(open(os.path.join(ROOT, 'research/strategy_lab/real_legs_graded.json')))
    G = [r for r in L if r.get('hit') is not None and r.get('p') and r.get('ask') and 0 < r['p'] <= 1 and 0 < r['ask'] < 1]
    res = dict(n_rows=len(L), n_graded=sum(r.get('hit') is not None for r in L), n_graded_p_ask=len(G),
               graded_by_date=dict(sorted(collections.Counter(r['date'] for r in G).items())))
    old = [r for r in G if r['date'] <= '2026-11-12']; new = [r for r in G if r['date'] in NEW]; n28 = [r for r in G if r['date'] == '2026-11-28']
    A = {}
    A['v1_nights_all'] = score(old); A['new_nights_all'] = score(new); A['nov28_partial'] = score(n28)
    for sp in ('nba', 'nhl', 'nfl', 'cfb'):
        A[f'new_{sp}'] = score([r for r in new if r['sport'] == sp])
        A[f'v1_{sp}'] = score([r for r in old if r['sport'] == sp])
    A['new_all_model_lt_.95'] = score([r for r in new if r['p'] < 0.95])
    res['calibration'] = A
    # B) frozen v1 rules forward
    for l in G: l['game'] = bt.game_of(l['ticker']); l['player'] = bt.player_of(l['ticker'])
    by = collections.defaultdict(list)
    for l in G: by[l['date']].append(l)
    nb = {d: by[d] for d in NEW}
    ob = {d: by[d] for d in sorted(by) if d <= '2026-11-12'}
    rules = [('k5_.70_nocap_w0', 5, .70, 99, 0.0, 'flat', None), ('k4_.70_1pg_w0', 4, .70, 1, 0.0, 'flat_edge', None),
             ('k5_.70_2pg_w0', 5, .70, 2, 0.0, 'kelly', 0.10), ('k5_.70_2pg_w0', 5, .70, 2, 0.0, 'kelly', 0.25),
             ('POSTHOC_k5_.70_nocap_w1_pure_market', 5, .70, 99, 1.0, 'flat', None)]
    B = {}
    for name, k, thr, gm, w, st, fr in rules:
        for mode in (1.0, round(1 / 0.9365, 4), 1.3, 'haircut'):  # 1/0.9365 = empirical median fill ratio, tickets <=10 legs (EXP1)
            s = bt.simulate(build(nb, k, thr, gm, w, mode), st, fr)
            B[f'{name}|{st}{fr or ""}|{mode}'] = bt.strip(s) | dict(roi_ci_nights=bt.boot_roi(s['recs']) if s['recs'] else None,
                                                                    hit_wilson=bt.wilson(s['wins'], s['n']) if s['n'] else None)
    res['frozen_v1_rules_forward_nov20_27'] = B
    # whole grid persistence, flat staking, markup 1.0
    Ks = [2, 3, 4, 5]; THR = [0.70, 0.75, 0.80, 0.85]; GM = [1, 2, 99]; WS = [0.0, 0.5, 1.0]
    pairs = []
    for k, thr, gm, w in itertools.product(Ks, THR, GM, WS):
        a = bt.simulate(build(ob, k, thr, gm, w, 1.0), 'flat'); b = bt.simulate(build(nb, k, thr, gm, w, 'haircut'), 'flat')
        if a['n'] >= 20 and b['n'] >= 10: pairs.append((a['roi'], b['roi'], k, thr, gm, w, b['n']))
    tr = [p[0] for p in pairs]; te = [p[1] for p in pairs]
    res['grid_persistence'] = dict(n_rules=len(pairs), spearman_v1_vs_new=round(bt.spearman(tr, te), 3),
                                   share_v1_pos=round(sum(x > 0 for x in tr) / len(tr), 3), share_new_pos=round(sum(x > 0 for x in te) / len(te), 3),
                                   median_new_roi=round(statistics.median(te), 4), mean_new_roi=round(statistics.mean(te), 4),
                                   best_new=max(pairs, key=lambda p: p[1]), by_w={w: round(statistics.mean(p[1] for p in pairs if p[5] == w), 4) for w in WS})
    json.dump(res, open(OUT, 'w'), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))

if __name__ == '__main__':
    main()

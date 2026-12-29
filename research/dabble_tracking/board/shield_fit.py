#!/usr/bin/env python3
"""Fit: Dabble public-feed decimal price -> app multiplier tag, from Blaine's 2026-12-08 2:01 PM PT screenshots
(30 sides, 15 legs x both sides) joined to feed prices (builders/2026-12-08_dabble/cands.json, captured ~12:57 PM PT,
and a fresh public pull). Model: monotone step function of the side's decimal price (ordered tag ladder
0.5<0.6<0.7<...standard...<1.3<1.4<1.5<1.6), fitted by dynamic programming (min misclassifications, then min |tag error|).
Baseline: m = a + b*ln(dec) rounded to the nearest tag. Reports exact-tag hit rate, MAE, leave-one-out versions.
Usage: python3 shield_fit.py [--feed fresh_feed_snapshot.json]   (read-only; writes shield_fit_2026-12-08.json)
"""
import json, math, sys, os, argparse, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
TAGS = [0.5, 0.6, 0.7, 1.3, 1.4, 1.5, 1.6]


def _legs():
    s = importlib.util.spec_from_file_location('legs', os.path.join(HERE, 'screenshot_legs_20261208.py'))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def fit_steps(points):
    """points: [(dec, tag)] -> cutoffs list (len 6) between consecutive ladder tags."""
    pts = sorted(points)
    n, L = len(pts), len(TAGS)
    INF = (10**9, 10**9)
    # dp[i][k] = best (miss, abs) for first i points with point i-1 assigned label <=k nondecreasing
    dp = [[INF] * L for _ in range(n + 1)]
    back = [[None] * L for _ in range(n + 1)]
    for k in range(L): dp[0][k] = (0, 0)
    for i in range(1, n + 1):
        d, t = pts[i - 1]; ti = TAGS.index(t)
        for k in range(L):
            cost = (0 if k == ti else 1, abs(TAGS[k] - t))
            best, arg = INF, None
            for j in range(k + 1):
                c = dp[i - 1][j]
                v = (c[0] + cost[0], c[1] + cost[1])
                if v < best: best, arg = v, j
            dp[i][k] = best; back[i][k] = arg
    k = min(range(L), key=lambda k: dp[n][k]); lab = [0] * n
    for i in range(n, 0, -1):
        lab[i - 1] = k; k = back[i][k]
    cuts = []
    for lvl in range(1, L):
        lo = [pts[i][0] for i in range(n) if lab[i] < lvl]
        hi = [pts[i][0] for i in range(n) if lab[i] >= lvl]
        cuts.append(round((max(lo) + min(hi)) / 2, 3) if lo and hi else None)
    return cuts


def step_predict(cuts, dec):
    k = 0
    for c in cuts:
        if c is not None and dec >= c: k += 1
    return TAGS[k]


def lsq_fit(points):
    xs = [math.log(d) for d, _ in points]; ys = [t for _, t in points]
    n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def lsq_predict(ab, dec):
    v = ab[0] + ab[1] * math.log(dec)
    return min(TAGS, key=lambda t: abs(t - v))


def build_points(source='cands', feed_rows=None):
    L = _legs(); out = []; failed = []
    if source == 'cands':
        c = json.load(open(os.path.join(HERE, '../builders/2026-12-08_dabble/cands.json')))
        idx = {(r['league'], r['player'], r['stat'], r['line'], r['side']): r for r in c}
        for lg, p, team, g, stat, raw, line, lm, mm, sel in L.LEGS:
            for side, tag in (('under', lm), ('over', mm)):
                r = idx.get((lg, p, stat, line, side))
                if r is None: failed.append((p, side, 'no cands row')); continue
                out.append(dict(player=p, side=side, line=line, stat=stat, dec=r['dabble_decimal'], opp=r['opp_decimal'], tag=tag, upd=r['updated']))
    else:
        RAW = {('nhl', 'shots_on_goal'): 'shots', ('nba', 'threes'): 'three-made'}
        idx = {(r['league'], r['player'], r['raw_type'], r['line']): r for r in feed_rows}
        for lg, p, team, g, stat, raw, line, lm, mm, sel in L.LEGS:
            r = idx.get((lg, p, RAW.get((lg, stat), stat), line))
            if r is None: failed.append((p, 'both', 'not in fresh feed (game started/removed)')); continue
            for side, tag in (('under', lm), ('over', mm)):
                out.append(dict(player=p, side=side, line=line, stat=stat, dec=r[('over' if side == 'over' else 'under') + '_price'],
                                opp=r[('under' if side == 'over' else 'over') + '_price'], tag=tag, upd=r.get(side + '_upd')))
    return out, failed


def evaluate(pts):
    pairs = [(p['dec'], p['tag']) for p in pts]
    cuts = fit_steps(pairs); ab = lsq_fit(pairs)
    res = {}
    for name, pred in (('step', lambda tr, d: step_predict(fit_steps(tr), d)), ('loglinear', lambda tr, d: lsq_predict(lsq_fit(tr), d))):
        ins = [(step_predict(cuts, d) if name == 'step' else lsq_predict(ab, d), t) for d, t in pairs]
        loo = [(pred([q for j, q in enumerate(pairs) if j != i], pairs[i][0]), pairs[i][1]) for i in range(len(pairs))]
        f = lambda L_: dict(exact=sum(abs(a - b) < 1e-9 for a, b in L_) / len(L_), mae=sum(abs(a - b) for a, b in L_) / len(L_),
                            within_0_1=sum(abs(a - b) <= 0.1001 for a, b in L_) / len(L_))
        res[name] = dict(in_sample=f(ins), leave_one_out=f(loo))
    misses = [dict(player=p['player'], side=p['side'], dec=p['dec'], actual=p['tag'], fitted=step_predict(cuts, p['dec'])) for p in pts if step_predict(cuts, p['dec']) != p['tag']]
    loo_miss = []
    for i, p in enumerate(pts):
        tr = [(q['dec'], q['tag']) for j, q in enumerate(pts) if j != i]
        pr = step_predict(fit_steps(tr), p['dec'])
        if pr != p['tag']: loo_miss.append(dict(player=p['player'], side=p['side'], dec=p['dec'], actual=p['tag'], loo_pred=pr))
    return dict(n=len(pts), cutoffs=dict(zip(['0.5|0.6', '0.6|0.7', '0.7|1.3', '1.3|1.4', '1.4|1.5', '1.5|1.6'], cuts)) if False else cuts,
                loglinear=dict(a=ab[0], b=ab[1]), metrics=res, step_misses=misses, step_loo_misses=loo_miss)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--feed'); a = ap.parse_args()
    out = {}
    pts, failed = build_points('cands'); out['cands_1257pm'] = dict(evaluate(pts), unmatched=failed, points=pts)
    if a.feed:
        fr = json.load(open(a.feed))['rows']
        pts2, failed2 = build_points('fresh', fr); out['fresh_feed'] = dict(evaluate(pts2), unmatched=failed2, points=pts2)
    json.dump(out, open(os.path.join(HERE, 'shield_fit_2026-12-08.json'), 'w'), indent=1)
    for k, v in out.items():
        print(k, 'n', v['n'], 'cuts(0.5|0.6,0.6|0.7,0.7|1.3,1.3|1.4,1.4|1.5,1.5|1.6)', v['cutoffs'])
        print(json.dumps(v['metrics'])); print('misses', v['step_misses']); print('loo misses', v['step_loo_misses']); print('unmatched', v['unmatched'])

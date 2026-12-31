#!/usr/bin/env python3
"""GB-221 item 6: posted -> filled payout curve (ARXIV-1 M3 isotonic), refit on the pre-holdout
RFQ fill panel (fills placed before 2026-12-28). Read-only. Used to estimate the filled multiple a
posted ticket is expected to receive, and the posted multiple needed for a filled target."""
import json, math, sys
from pathlib import Path
ROOT = Path('/workspace/master-betting')
CACHE = ROOT/'research/accel/ladder/fill_curve_knots.json'


def fit():
    import numpy as np
    from sklearn.isotonic import IsotonicRegression
    sys.path.insert(0, str(ROOT))
    src = (ROOT/'research/strategy_lab/arxiv1_fill_payout.py').read_text()
    # Reuse ARXIV-1's panel construction verbatim (it asserts the locked spec hash) without running its analysis.
    cut = src.index('eval_rows = []')
    ns = {'__name__': 'arxiv1_panel', '__file__': str(ROOT/'research/strategy_lab/arxiv1_fill_payout.py')}
    cwd = Path.cwd()
    import os
    os.chdir(ROOT)
    try:
        exec(compile(src[:cut], 'arxiv1_fill_payout.py', 'exec'), ns)
    finally:
        os.chdir(cwd)
    panel = ns['panel']
    lp = np.array([t['logP'] for t in panel]); lf = np.array([t['logF'] for t in panel])
    m = IsotonicRegression(increasing=True, out_of_bounds='clip').fit(lp, lf)
    xs = np.linspace(lp.min(), lp.max(), 400)
    knots = [[float(x), float(y)] for x, y in zip(xs, m.predict(xs))]
    out = dict(n=len(panel), logP_min=float(lp.min()), logP_max=float(lp.max()), knots=knots,
               source='research/strategy_lab/arxiv1_fill_payout.py panel (pre-holdout, placed before 2026-12-28)')
    CACHE.write_text(json.dumps(out))
    return out


_C = None


def _curve():
    global _C
    if _C is None:
        _C = json.loads(CACHE.read_text()) if CACHE.exists() else fit()
    return _C


def expected_filled(posted):
    c = _curve()
    if not posted or posted <= 0:
        return 0.0
    x = math.log(posted)
    k = c['knots']
    if x <= k[0][0]:
        return math.exp(k[0][1])
    if x >= k[-1][0]:
        return math.exp(k[-1][1])
    lo, hi = 0, len(k) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if k[mid][0] <= x:
            lo = mid
        else:
            hi = mid
    x0, y0 = k[lo]; x1, y1 = k[hi]
    y = y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y0
    return math.exp(y)


def posted_needed(target_filled):
    c = _curve()
    lt = math.log(target_filled)
    for x, y in c['knots']:
        if y >= lt - 1e-12:
            return math.exp(x)
    return None


if __name__ == '__main__':
    c = fit()
    print('panel n', c['n'], 'posted range', round(math.exp(c['logP_min']), 2), round(math.exp(c['logP_max']), 1))
    for t in (50, 100, 250, 500, 1000):
        p = posted_needed(t)
        print(t, 'needs posted', round(p, 1) if p else None)
    for p in (5, 12.7, 20, 50, 150, 400, 523, 1094, 2000, 5000):
        print('posted', p, '-> expected filled', round(expected_filled(p), 1))

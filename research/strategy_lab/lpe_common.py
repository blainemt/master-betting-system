"""Shared helpers for LARGE_PARLAY_EDGE experiments (Exp 92-96). Paper-only, read-only."""
import json, math, os, re, collections, datetime as dt
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PT = dt.timezone(dt.timedelta(hours=-8))  # all Nov-Dec 2026 dates here are PST except Oct/early Nov PDT; day label uses ledger's own offset

def fee(price, contracts=1.0):
    """Kalshi taker fee, dollars: 0.07*C*P*(1-P) (fractional contracts, no cent rounding observed on fp fills)."""
    return 0.07 * contracts * price * (1 - price)

def ret_pts(y, a):  # per-contract return in pts of $1 notional, win=1 : (y - a - 0.07 a (1-a))*100
    return (y - a - 0.07 * a * (1 - a)) * 100

def boot_cluster(vals, clusters, stat, B=4000, seed=7):
    """Cluster bootstrap of stat(list_of_vals) resampling whole clusters."""
    rng = np.random.default_rng(seed)
    cl = collections.defaultdict(list)
    for v, c in zip(vals, clusters): cl[c].append(v)
    keys = list(cl); out = []
    for _ in range(B):
        pick = rng.integers(0, len(keys), len(keys))
        s = [x for i in pick for x in cl[keys[i]]]
        out.append(stat(s))
    out = np.array([o for o in out if o == o])
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))

def holdout_line(dates, games=None, label=''):
    ds = sorted(set(dates))
    n_days = len(ds)
    g = len(set(games)) if games is not None else None
    return dict(label=label, date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=n_days,
                n_games=g, too_short=bool(n_days < 14))

def pb_lambda_upper(c, wins, conf=0.95, B=20000, seed=3):
    """Largest lam s.t. P(Wins <= observed | hit_i = min(1, lam*c_i)) >= 1-conf (one-sided upper bound on hit-rate multiple of break-even)."""
    rng = np.random.default_rng(seed); c = np.asarray(c)
    U = rng.random((B, len(c)))
    def p_le(lam):
        return float(np.mean((U < np.minimum(1, lam * c)).sum(1) <= wins))
    lo, hi = 0.0, 50.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if p_le(mid) >= (1 - conf): lo = mid
        else: hi = mid
    return lo

def pb_lambda_lower(c, wins, conf=0.95, B=20000, seed=4):
    rng = np.random.default_rng(seed); c = np.asarray(c)
    U = rng.random((B, len(c)))
    def p_ge(lam):
        return float(np.mean((U < np.minimum(1, lam * c)).sum(1) >= wins))
    lo, hi = 0.0, 50.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if p_ge(mid) >= (1 - conf): hi = mid
        else: lo = mid
    return hi

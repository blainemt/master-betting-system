"""Single-unit actual-price returns and event-cluster inference."""
import numpy as np


def profit(actual, line, side, decimal):
    if actual == line:
        return 0.0
    return decimal - 1 if (actual > line) == (side == 'over') else -1.0


def earlier(train_season, test_season):
    return train_season < test_season


def bh(ps):
    p = np.asarray(ps, dtype=float)
    if not len(p):
        return []
    order = np.argsort(p)
    q = np.minimum.accumulate((p[order] * len(p) / np.arange(1, len(p)+1))[::-1])[::-1]
    out = np.empty(len(p)); out[order] = np.minimum(q, 1)
    return out.tolist()


def clustered(values, events, reps=9999, seed=21021):
    """Resample entire games; centered bootstrap null, not sign flips of bets.

    Returns percentile CI and finite Monte Carlo one/two-sided p values.
    Empty and one-game populations cannot establish significance.
    """
    if not len(values):
        return dict(roi=None, ci=[None, None], p=1., p_two=1.)
    v = np.asarray(values, float)
    _, ix = np.unique(events, return_inverse=True)
    n = np.bincount(ix); sums = np.bincount(ix, weights=v)
    observed = float(v.mean()); rng = np.random.default_rng(seed)
    bs = []; null = []
    centered = sums - observed*n
    for start in range(0, reps, 128):
        draws = rng.integers(0, len(n), (min(128, reps-start), len(n)))
        den = n[draws].sum(axis=1)
        bs.extend((sums[draws].sum(axis=1)/den).tolist())
        null.extend((centered[draws].sum(axis=1)/den).tolist())
    null = np.asarray(null)
    p = (1+int(np.sum(null >= observed)))/(reps+1)
    pt = (1+int(np.sum(np.abs(null) >= abs(observed))))/(reps+1)
    if len(n) < 2:
        p = pt = 1.
    return dict(roi=observed, ci=np.quantile(bs, [.025, .975]).tolist(), p=p, p_two=pt)

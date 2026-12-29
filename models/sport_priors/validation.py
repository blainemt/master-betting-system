"""Metrics and conservative admission checks, clustered by game, not quote row."""
import math
import numpy as np


def metrics(p, y, groups=None):
    p, y = np.asarray(p, float), np.asarray(y, float)
    if not len(p):
        return {'n': 0}
    c = np.clip(p, 1e-6, 1-1e-6)
    bins = []
    for k in range(10):
        ix = (p >= k/10) & ((p < (k+1)/10) if k < 9 else (p <= 1))
        n = int(ix.sum())
        bins.append(dict(bucket=f'{k*10}-{(k+1)*10}', n=n,
                         predicted=float(p[ix].mean()) if n else None, observed=float(y[ix].mean()) if n else None))
    return dict(n=len(p), games=len(set(groups)) if groups is not None else None,
                logloss=float(np.mean(-y*np.log(c)-(1-y)*np.log1p(-c))),
                brier=float(np.mean((p-y)**2)), predicted=float(p.mean()), observed=float(y.mean()),
                ece=float(sum(b['n']*abs(b['predicted']-b['observed']) for b in bins if b['n'])/len(p)), buckets=bins)


def cluster_interval(values, groups, draws=500):
    if not len(values):
        return None
    totals = {}
    for v, g in zip(values, groups):
        s, n = totals.get(g, (0., 0))
        totals[g] = (s+float(v), n+1)
    if len(totals) < 2:
        return None
    a = np.asarray(list(totals.values()))
    rng = np.random.default_rng(1102)
    idx = rng.integers(0, len(a), size=(draws, len(a)))
    sums = a[idx].sum(axis=1)
    return np.quantile(sums[:, 0]/sums[:, 1], [.025, .975]).tolist()


def paired_loss(p0, p1, y, groups):
    def loss(p):
        p = np.clip(p, 1e-6, 1-1e-6)
        return -y*np.log(p)-(1-y)*np.log1p(-p)
    v = loss(p0)-loss(p1)
    return dict(baseline_minus_candidate=float(v.mean()), game_cluster_95=cluster_interval(v, groups))


def kalshi_cost(ask, contracts=1, multiplier=1., quantum=.01):
    """Conservative per-fill fee rounding. July 2026 formula supports centicents;
    use a cent for recorded fills without series/rounding receipts, label assumed.
    """
    if not 0 < ask < 1 or contracts < 1 or multiplier < 0:
        raise ValueError('Invalid contract price/quantity/multiplier')
    fee = math.ceil((.07*multiplier*contracts*ask*(1-ask)-1e-12)/quantum)*quantum
    return ask + fee/contracts


def calibrated_bucket_gate(rows, probability):
    """Held-out bucket only; this establishes statistical calibration, not edge."""
    b = min(9, int(probability*10))
    chosen = [r for r in rows if min(9, int(r['p']*10)) == b]
    if len(chosen) < 200 or len({r['gid'] for r in chosen}) < 30:
        return dict(proven=False, n=len(chosen), reason='need 200 held-out observations and 30 independent games in this bucket')
    ci = cluster_interval([r['p']-r['y'] for r in chosen], [r['gid'] for r in chosen])
    proven = bool(ci and ci[0] >= -.05 and ci[1] <= .05)
    return dict(proven=proven, n=len(chosen), calibration_error_95=ci,
                reason='held-out calibration error interval must be entirely within +/-5 percentage points')


def validation_index(rows):
    """Compile fixed line/season/side/bucket gates once per generation."""
    groups = {}
    for r in rows:
        for side in ('over', 'under'):
            p = r['p'] if side == 'over' else 1-r['p']
            y = r['y'] if side == 'over' else 1-r['y']
            bucket = min(9, int(p*10))
            key = (float(r['line']), r['season'], side, bucket)
            groups.setdefault(key, []).append(dict(p=p, y=y, gid=r['gid']))
    return {key: calibrated_bucket_gate(group, (key[3]+.5)/10) for key, group in groups.items()}

"""Research-only, deterministic partial-pooling logit recalibration.

Call fit() using only settled, pre-decision training rows; then predict().
Keys: sport, market, side, p, y. No I/O, dates or live-system dependencies.
"""
from collections import defaultdict
from math import exp, isfinite, log


def _sigmoid(x):
    if x >= 0:
        return 1 / (1 + exp(-x))
    z = exp(x)
    return z / (1 + z)


def _logit(p):
    p = min(1 - 1e-6, max(1e-6, p))
    return log(p / (1 - p))


def _offset(rows, center, penalty):
    # Penalized log loss, Newton updates; strictly convex with positive penalty.
    a = center
    for _ in range(40):
        g, h = penalty * (a - center), penalty
        for p, y in rows:
            q = _sigmoid(_logit(p) + a)
            g += q - y
            h += q * (1 - q)
        step = g / h
        a -= step
        if abs(step) < 1e-10:
            break
    return a


def fit(rows, sport_penalty=4.0, group_penalty=20.0):
    """Fit sport offsets with sport/market/side offsets shrunk to their sport.

    Values are fresh plain dictionaries. Penalties are ridge precision, not a
    claim of independent observations. Caller must enforce chronology/validity.
    """
    if sport_penalty <= 0 or group_penalty <= 0:
        raise ValueError('penalties must be positive')
    sports, groups = defaultdict(list), defaultdict(list)
    for r in rows:
        p, y = r['p'], r['y']
        if not isinstance(p, (int, float)) or not isfinite(p) or not 0 < p < 1 or y not in (0, 1):
            raise ValueError('p must be finite and in (0,1); y must be binary')
        s, m, side = r['sport'], r['market'], r['side']
        sports[s].append((p, y)); groups[(s, m, side)].append((p, y))
    parent = {s: _offset(v, 0., sport_penalty) for s, v in sports.items()}
    child = {k: _offset(v, parent[k[0]], group_penalty) for k, v in groups.items()}
    return {'sport_offsets': parent, 'group_offsets': child}


def predict(p, sport, market, side, model):
    """Return calibrated p. Unseen group uses its sport; unseen sport is raw."""
    if not isinstance(p, (int, float)) or not isfinite(p) or not 0 < p < 1:
        raise ValueError('p must be finite and in (0,1)')
    if sport not in model['sport_offsets']:
        return p
    a = model['group_offsets'].get((sport, market, side), model['sport_offsets'][sport])
    return _sigmoid(_logit(p) + a)

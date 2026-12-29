"""Small, isolated probability challenger. Does not grant venue certificates."""
import math

EPSILONS = (0., .0025, .005, .01, .02, .04, .06, .10)
BANDS = ((.95, .97), (.97, .99), (.99, 1.00000001))


def band(p):
    return next((i for i, (lo, hi) in enumerate(BANDS) if lo <= p < hi), None)


def logloss(p, y):
    p = min(1 - 1e-6, max(1e-6, p))
    return -y * math.log(p) - (1 - y) * math.log1p(-p)


def rank(row, index):
    lo, hi = BANDS[index]
    midpoint = (lo + min(hi, 1.)) / 2
    return (abs(row['p'] - midpoint), str(row.get('pid', '')),
            float(row.get('line') or 0), row['contract_id'])


def representatives(rows):
    """One row per family/raw-band/game, using no outcome or market price."""
    chosen = {}
    for row in rows:
        index = band(row['p'])
        if index is None:
            continue
        key = (row['family'], index, row['gid'])
        if key not in chosen or rank(row, index) < rank(chosen[key], index):
            chosen[key] = dict(row, band=index)
    return sorted(chosen.values(), key=lambda r: (r['family'], r['band'], r['date'], r['gid']))


def fit(rows):
    """2025 outcomes only; the source p is always an available candidate."""
    train = representatives(r for r in rows if r['date'][:4] == '2025')
    if len({(r['family'], r['band']) for r in train}) > 1:
        raise ValueError('Fit exactly one family and probability band')
    n, dates = len(train), len({r['date'] for r in train})
    support = dict(n=n, dates=dates, last_date=max((r['date'] for r in train), default=None))
    if n < 100 or dates < 20:
        return dict(fitted=False, epsilon=None, reason='fewer than 100 games or 20 training dates', **support)
    scores = [(sum(logloss((1 - e) * r['p'], r['y']) for r in train) / n, e) for e in EPSILONS]
    loss, epsilon = min(scores)
    return dict(fitted=True, epsilon=epsilon, train_logloss=loss, **support)


def apply(p, artifact):
    if not artifact['fitted']:
        return None
    return (1 - artifact['epsilon']) * p

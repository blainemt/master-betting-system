"""Frozen Family B numerical transforms; no data access or fitting."""
import math
from statistics import NormalDist

NORMAL = NormalDist()


def probability(x):
    if isinstance(x, bool) or not isinstance(x, (float, int)) or not math.isfinite(x) or not 0 <= x <= 1:
        raise ValueError('expected probability in [0,1]')
    return float(x)


def b1(ask, model):
    ask, model = probability(ask), probability(model)
    return ask + .5 * (model - ask)


def b2(ask):
    ask = probability(ask)
    g = 1.08 if ask >= .5 else .92
    return ask**g / (ask**g + (1 - ask)**g)


def b3(ask, bid):
    ask, bid = probability(ask), probability(bid)
    if bid > ask:
        raise ValueError('crossed quote')
    return ask - .07 * ask * (1 - ask) - .5 * (ask - bid)


def b5(ask, mid, old_mid):
    ask, mid, old_mid = map(probability, (ask, mid, old_mid))
    move = mid - old_mid
    return ask - .25 * move, ask + .25 * move


def negative_binomial_at_least(mean, threshold):
    """B6 count P(X >= integer threshold), variance mean*(1+.15*mean)."""
    if isinstance(mean, bool) or not isinstance(mean, (int, float)) or not math.isfinite(mean) or mean < 0:
        raise ValueError('invalid mean')
    if isinstance(threshold, bool) or not isinstance(threshold, int) or threshold < 0:
        raise ValueError('integer threshold required')
    if threshold == 0:
        return 1.0
    if mean == 0:
        return 0.0
    # r=1/.15; p=r/(r+mean). lgamma avoids a fragile recurrence from zero.
    r = 1 / .15
    p = r / (r + mean)
    terms = [math.exp(math.lgamma(k+r)-math.lgamma(r)-math.lgamma(k+1) + r*math.log(p) + k*math.log1p(-p)) for k in range(threshold)]
    return max(0.0, min(1.0, 1.0 - math.fsum(terms)))


def parlay_joint(probabilities, game_ids, intervals=2048):
    """B4 fixed equicorrelation Gaussian copula, deterministic Simpson integration.

    The latent normal factors are shared within each game, independent between
    games. Returns (independent, copula) for exactly three outcome probabilities.
    """
    if len(probabilities) != 3 or len(game_ids) != 3 or any(g is None or not str(g).strip() for g in game_ids):
        raise ValueError('three legs with game IDs required')
    if not isinstance(intervals, int) or intervals < 2 or intervals % 2:
        raise ValueError('even integration intervals required')
    ps = [probability(p) for p in probabilities]
    groups = {}
    for p, game in zip(ps, game_ids):
        groups.setdefault(str(game), []).append(p)
    independent = math.prod(ps)
    def joint(group):
        if 0 in group:
            return 0.0
        group = [p for p in group if p != 1]
        if not group:
            return 1.0
        if len(group) == 1:
            return group[0]
        thresholds = [NORMAL.inv_cdf(p) for p in group]
        step = 16 / intervals
        def f(z):
            return math.exp(-z*z/2) / math.sqrt(2*math.pi) * math.prod(NORMAL.cdf((t-math.sqrt(.15)*z)/math.sqrt(.85)) for t in thresholds)
        return step/3 * (f(-8)+f(8)+sum((4 if i%2 else 2)*f(-8+i*step) for i in range(1,intervals)))
    return independent, math.prod(joint(g) for g in groups.values())

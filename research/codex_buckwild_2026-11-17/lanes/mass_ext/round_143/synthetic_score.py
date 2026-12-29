"""Synthetic-only exercise for R141's pair economics; NO I/O or live grading.

The literal input marker is a guardrail, not a seal or source authenticator.
Review, provenance validation, and release gating are required before adapting
this code for any actual cohort.  Never pass it real or sealed observations.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from math import isfinite
import numpy as np
from scipy.stats import t

D = Decimal
MIN_GAMES = 20


@dataclass(frozen=True)
class Example:
    game: str
    winner: int | None
    spread: int | None
    winner_yes_ask: str
    spread_no_ask: str
    winner_no_ask: str
    spread_yes_ask: str


def cost(price, slip=D('0'), rounded=False):
    p = D(price) + slip
    if not p.is_finite() or p < 0 or p > 1:
        raise ValueError('invalid stressed price')
    f = D('.07') * p * (1-p)
    if rounded:
        f = (100*f).to_integral_value(rounding=ROUND_CEILING) / 100
    return p + f


def pair(row, direction, slip=D('0'), rounded=False):
    if row.winner is None or row.spread is None:
        return None
    if type(row.winner) is not int or type(row.spread) is not int or row.winner not in (0, 1) or row.spread not in (0, 1):
        raise ValueError('nonbinary result')
    if row.spread > row.winner:
        raise ValueError('spread result cannot imply a loss')
    if direction == 'A':
        prices = (row.winner_yes_ask, row.spread_no_ask)
        pay = row.winner + 1 - row.spread
    elif direction == 'B':
        prices = (row.winner_no_ask, row.spread_yes_ask)
        pay = 1 - row.winner + row.spread
    else:
        raise ValueError('unknown direction')
    investment = sum((cost(p, slip, rounded) for p in prices), D(0))
    return float(D(pay) - investment), float(investment)


def adjust(ps):
    """BH and BY adjusted p-values over all registered slots, including p=1."""
    ps = np.asarray(ps, dtype=float)
    if ps.shape != (2,) or not np.all(np.isfinite(ps)) or np.any((ps < 0) | (ps > 1)):
        raise ValueError('expected two valid p-values')
    order = np.argsort(ps, kind='stable')
    ranks = np.arange(1, 3)
    q_sorted = np.minimum.accumulate((ps[order] * 2 / ranks)[::-1])[::-1]
    out = np.empty(2)
    out[order] = np.minimum(q_sorted, 1.)
    return out, np.minimum(1., out * 1.5)


def summarize(rows, direction, seed=141, draws=10000):
    base = []
    stress = []
    rounded = []
    missing = 0
    stress_excluded = 0
    for r in rows:
        v = pair(r, direction)
        if v is None:
            missing += 1
            continue
        base.append(v)
        rounded.append(pair(r, direction, rounded=True))
        try:
            stress.append(pair(r, direction, slip=D('.01')))
        except ValueError as e:
            if str(e) != 'invalid stressed price':
                raise
            stress_excluded += 1
    def roi(v):
        return sum(x[0] for x in v) / sum(x[1] for x in v) if v and sum(x[1] for x in v) > 0 else None
    n = len(base)
    pvalue = 1.
    ci = None
    mean = None
    if n:
        arr = np.array(base)
        mean = float(np.mean(arr[:, 0]))
        if n >= MIN_GAMES:
            sd = float(np.std(arr[:, 0], ddof=1))
            if np.ptp(arr[:, 0]) > 0 and sd > 0 and isfinite(sd):
                pvalue = float(2*t.sf(abs(mean/(sd/np.sqrt(n))), n-1))
        if n >= 2 and np.all(arr[:, 1] > 0):
            # Rows are already unique games, so each sampled row is one game.
            rng = np.random.default_rng(seed)
            ix = rng.integers(0, n, size=(draws, n))
            sample = arr[ix]
            boot = sample[:, :, 0].sum(axis=1) / sample[:, :, 1].sum(axis=1)
            ci = [float(x) for x in np.percentile(boot, [2.5, 97.5])]
    return dict(n=n, missing=missing, mean_profit=mean, p=pvalue,
                roi=roi(base), roi_ci=ci, rounded_roi=roi(rounded),
                stress_n=len(stress), stress_excluded=stress_excluded,
                stress_roi=roi(stress))


def run_synthetic(rows, *, marker, seed=141, draws=10000):
    if marker != 'SYNTHETIC FIXTURE ONLY':
        raise ValueError('synthetic fixture marker required')
    if any(not isinstance(r, Example) or not r.game.startswith('SYNTH-') for r in rows):
        raise ValueError('only explicitly named synthetic fixture games')
    if len({r.game for r in rows}) != len(rows):
        raise ValueError('duplicate game')
    if type(draws) is not int or draws < 1:
        raise ValueError('invalid draw count')
    a = summarize(rows, 'A', seed, draws)
    b = summarize(rows, 'B', seed, draws)
    bh, by = adjust([a['p'], b['p']])
    return {'A': a, 'B': b, 'BH': bh.tolist(), 'BY': by.tolist(), 'family_size': 2}

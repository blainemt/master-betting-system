"""Offline paired scoring arithmetic; callers must establish data eligibility."""
import math
import random
from numbers import Real


def _prob(value, name):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f'{name} must be a finite probability')
    return float(value)


def _loss(p, y):
    brier = (p - y) ** 2
    q = min(0.999, max(0.001, p))
    return brier, -math.log(q if y else 1 - q)


def _quantile(values, q):
    values = sorted(values)
    pos = (len(values) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def paired_scores(rows, *, bootstrap_draws=0, seed=0):
    """Score equally weighted snapshots, resampling whole game clusters.

    Required row fields: game (nonempty string), y (integer 0 or 1), clock,
    ignore, and optionally ask (all rows or none). Differences are clock minus
    comparator. Intervals are percentile intervals over cluster-bootstrap draws.
    This function does not authenticate, select, deduplicate or freeze rows.
    """
    if not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError('rows must be a nonempty list or tuple')
    if isinstance(bootstrap_draws, bool) or not isinstance(bootstrap_draws, int) or bootstrap_draws < 0:
        raise ValueError('bootstrap_draws must be a nonnegative integer')
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError('seed must be an integer')
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError('each row must be a dict')
    has_ask = ['ask' in row for row in rows]
    if any(has_ask) and not all(has_ask):
        raise ValueError('ask must be provided for all rows or none')
    priced = all(has_ask)
    names = ['clock_minus_ignore'] + (['clock_minus_ask', 'ignore_minus_ask'] if priced else [])
    grouped = {}
    for row in rows:
        game = row.get('game')
        y = row.get('y')
        if not isinstance(game, str) or not game.strip():
            raise ValueError('game must be a nonempty string')
        if isinstance(y, bool) or not isinstance(y, int) or y not in (0, 1):
            raise ValueError('y must be integer 0 or 1')
        clock = _loss(_prob(row.get('clock'), 'clock'), y)
        ignore = _loss(_prob(row.get('ignore'), 'ignore'), y)
        diffs = {'clock_minus_ignore': tuple(a - b for a, b in zip(clock, ignore))}
        if priced:
            ask = _loss(_prob(row.get('ask'), 'ask'), y)
            diffs['clock_minus_ask'] = tuple(a - b for a, b in zip(clock, ask))
            diffs['ignore_minus_ask'] = tuple(a - b for a, b in zip(ignore, ask))
        grouped.setdefault(game, []).append(diffs)
    games = list(grouped)
    if bootstrap_draws and len(games) < 2:
        raise ValueError('cluster interval requires at least two games')

    def aggregate(sample):
        return {name: {metric: math.fsum(row[name][idx] for row in sample) / len(sample)
                       for idx, metric in enumerate(('brier', 'log_loss'))}
                for name in names}

    observed = aggregate([row for game in games for row in grouped[game]])
    result = {'n': len(rows), 'n_games': len(games), 'n_ask': len(rows) if priced else 0,
              'differences': observed}
    if bootstrap_draws:
        rng = random.Random(seed)
        samples = {name: {metric: [] for metric in ('brier', 'log_loss')} for name in names}
        for _ in range(bootstrap_draws):
            drawn = [games[rng.randrange(len(games))] for _ in games]
            stat = aggregate([row for game in drawn for row in grouped[game]])
            for name in names:
                for metric in ('brier', 'log_loss'):
                    samples[name][metric].append(stat[name][metric])
        result['interval_95'] = {name: {metric: [_quantile(v, .025), _quantile(v, .975)]
                                       for metric, v in metrics.items()}
                                 for name, metrics in samples.items()}
    return result

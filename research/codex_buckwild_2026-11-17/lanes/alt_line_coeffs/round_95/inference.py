"""Synthetic-only full walk-forward game bootstrap. No I/O or data loader."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_94'))
from interactions import FAMILIES, fit, predict, scale, validate


def scores(y, p):
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    if y.shape != p.shape or not np.all(np.isfinite(p)) or np.any((p <= 0) | (p >= 1)):
        raise ValueError('invalid probabilities')
    return np.column_stack(((p-y)**2, -(y*np.log(p)+(1-y)*np.log1p(-p))))


def holm(p):
    p = np.asarray(p, dtype=float)
    if p.ndim != 1 or len(p) != 4 or not np.all(np.isfinite(p)) or np.any((p < 0) | (p > 1)):
        raise ValueError('four valid p-values required')
    order = np.argsort(p, kind='stable')
    result = np.empty(4)
    maximum = 0.
    for rank, i in enumerate(order):
        maximum = max(maximum, (4-rank)*p[i])
        result[i] = min(1., maximum)
    return result


def design(rows):
    rows = validate(rows)
    months = sorted({r['fold'] for r in rows})
    if len(months) < 2:
        raise ValueError('at least two months required')
    groups = {m: sorted({r['game_id'] for r in rows if r['fold'] == m}) for m in months}
    if any(len(games) < 2 for games in groups.values()):
        raise ValueError('at least two distinct games per month required')
    cutoffs = {m: min(r['decision_at'] for r in rows if r['fold'] == m) for m in months}
    return rows, months, groups, cutoffs


def draw_weights(groups, rng):
    weights = {}
    for games in groups.values():
        counts = Counter(rng.choice(games, size=len(games), replace=True))
        weights.update({game: counts[game] for game in games})
    return weights


def evaluate(rows, months, cutoffs, weights):
    """Use each game's single multiplicity across all folds, including later training."""
    sums = np.zeros((2, 2, 2))  # family, base/nested contrast, metric
    n = 0
    for month in months[1:]:
        cutoff = cutoffs[month]  # fixed original cutoff, even if its game was not sampled
        train = [r for r in rows if r['fold'] < month and r['label_known_at'] < cutoff
                 for _ in range(weights[r['game_id']])]
        test = [r for r in rows if r['fold'] == month for _ in range(weights[r['game_id']])]
        if not train or not test:
            raise ValueError('empty training or evaluation fold')
        mean, sd = scale(train)
        y = [r['y'] for r in test]
        base = scores(y, [r['base_p'] for r in test])
        for i, family in enumerate(FAMILIES):
            b0 = fit(train, family, mean, sd, False)
            b1 = fit(train, family, mean, sd, True)
            nested = scores(y, predict(test, family, mean, sd, b0, False))
            candidate = scores(y, predict(test, family, mean, sd, b1, True))
            sums[i, 0] += (candidate-base).sum(axis=0)
            sums[i, 1] += (candidate-nested).sum(axis=0)
        n += len(test)
    result = sums / n
    if not np.all(np.isfinite(result)):
        raise ValueError('nonfinite statistic')
    return result


def bootstrap(rows, *, draws=1000, seed=95):
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 100:
        raise ValueError('at least 100 draws required')
    rows, months, groups, cutoffs = design(rows)
    weights = {g: 1 for games in groups.values() for g in games}
    point = evaluate(rows, months, cutoffs, weights)
    rng, samples, failures = np.random.default_rng(seed), [], 0
    for _ in range(draws):
        try:
            samples.append(evaluate(rows, months, cutoffs, draw_weights(groups, rng)))
        except (ValueError, RuntimeError, FloatingPointError):
            failures += 1
    if failures / draws > .05:
        raise ValueError(f'{failures}/{draws} failed draws exceed 5%')
    sample = np.asarray(samples)
    intervals = np.quantile(sample, [.025, .975], axis=0)
    # Basic bootstrap: compare |bootstrap estimate - original| to |original|.
    p = (1 + (np.abs(sample[:, :, 0, :] - point[:, 0, :]) >= np.abs(point[:, 0, :])).sum(axis=0)) / (len(sample)+1)
    adjusted = holm(p.reshape(-1)).reshape(2, 2)
    return {'point': point, 'ci95': intervals, 'p_holm_primary': adjusted,
            'attempted': draws, 'failed': failures, 'game_counts': {str(k): len(v) for k, v in groups.items()},
            'primary_order': [(family, metric) for family in FAMILIES for metric in ('brier', 'log_loss')]}

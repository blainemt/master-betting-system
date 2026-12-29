"""Synthetic-only refit bootstrap for round 98; no data loading or scoring CLI."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_98'))
from coherent_interaction import canonicalize, fit, predict_yes, scale


def design(rows):
    rows = canonicalize(rows)
    months = sorted({r['fold'] for r in rows})
    if len(months) < 2:
        raise ValueError('at least two months required')
    groups = {m: sorted({r['game_id'] for r in rows if r['fold'] == m}) for m in months}
    if any(len(games) < 2 for games in groups.values()):
        raise ValueError('at least two games per month required')
    cutoffs = {m: min(r['decision_at'] for r in rows if r['fold'] == m) for m in months}
    return rows, months, groups, cutoffs


def draw_weights(groups, rng):
    out = {}
    for games in groups.values():
        counts = Counter(rng.choice(games, len(games), replace=True))
        out.update({g: counts[g] for g in games})
    return out


def losses(y, p):
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    if y.shape != p.shape or not np.isfinite(p).all() or np.any((p <= 0) | (p >= 1)):
        raise ValueError('invalid probabilities')
    return np.column_stack(((p-y)**2, -(y*np.log(p)+(1-y)*np.log1p(-p))))


def evaluate(rows, months, cutoffs, weights):
    totals = np.zeros(2)
    n = 0
    for month in months[1:]:
        train = [r for r in rows if r['fold'] < month and r['label_known_at'] < cutoffs[month]
                 for _ in range(weights[r['game_id']])]
        test = [r for r in rows if r['fold'] == month for _ in range(weights[r['game_id']])]
        if not train or not test:
            raise ValueError('empty training or evaluation fold')
        mean, sd = scale(train)
        b0, b1 = fit(train, mean, sd, False), fit(train, mean, sd, True)
        y = [r['yes_y'] for r in test]
        p0 = predict_yes(test, mean, sd, b0, False)
        p1 = predict_yes(test, mean, sd, b1, True)
        totals += (losses(y, p1) - losses(y, p0)).sum(axis=0)
        n += len(test)
    result = totals/n
    if not np.isfinite(result).all():
        raise ValueError('nonfinite statistics')
    return result


def infer(point, sample):
    point, sample = np.asarray(point, dtype=float), np.asarray(sample, dtype=float)
    if point.shape != (2,) or sample.ndim != 2 or sample.shape[1] != 2 or len(sample) < 2:
        raise ValueError('two metrics and at least two draws required')
    if not np.isfinite(point).all() or not np.isfinite(sample).all():
        raise ValueError('nonfinite bootstrap statistics')
    if np.any(np.ptp(sample, axis=0) <= 1e-12 * np.maximum(1., np.max(np.abs(sample), axis=0))):
        raise ValueError('nonvarying bootstrap distribution')
    raw = (1 + (np.abs(sample-point) >= np.abs(point)).sum(axis=0))/(len(sample)+1)
    order = np.argsort(raw, kind='stable')
    adjusted = np.empty(2)
    adjusted[order[0]] = min(1., 2*raw[order[0]])
    adjusted[order[1]] = min(1., max(adjusted[order[0]], raw[order[1]]))
    return np.quantile(sample, [.025, .975], axis=0), raw, adjusted


def bootstrap(rows, *, draws=1000, seed=100):
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 100:
        raise ValueError('at least 100 draws required')
    rows, months, groups, cutoffs = design(rows)
    point = evaluate(rows, months, cutoffs, {g: 1 for games in groups.values() for g in games})
    rng, values, failures = np.random.default_rng(seed), [], 0
    for _ in range(draws):
        try:
            values.append(evaluate(rows, months, cutoffs, draw_weights(groups, rng)))
        except (ValueError, RuntimeError, FloatingPointError):
            failures += 1
    if failures/draws > .05:
        raise ValueError(f'{failures}/{draws} failed draws exceed 5%')
    ci, raw, adjusted = infer(point, values)
    return {'metrics': ('brier', 'log_loss'), 'point': point, 'ci95': ci,
            'p_raw': raw, 'p_holm': adjusted, 'attempted': draws, 'failed': failures,
            'game_counts': {str(m): len(g) for m, g in groups.items()}}

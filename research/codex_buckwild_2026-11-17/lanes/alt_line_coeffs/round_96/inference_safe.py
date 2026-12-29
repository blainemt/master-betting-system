"""Synthetic-only guarded interaction bootstrap. Not a real-data scorer."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_95'))
from inference import design, draw_weights, evaluate, holm


def guarded_pvalues(point, samples):
    """Null-centered two-sided tests; reject nonvarying primary draws.

    A degenerate bootstrap cannot identify game-sampling uncertainty. This
    conservative guard prevents a nonzero estimate with zero spread from
    acquiring the smallest possible Monte Carlo p-value.
    """
    point = np.asarray(point, dtype=float)
    samples = np.asarray(samples, dtype=float)
    if point.shape != (2, 2) or samples.ndim != 3 or samples.shape[1:] != (2, 2) or len(samples) < 2:
        raise ValueError('expected four primary statistics and at least two draws')
    if not np.isfinite(point).all() or not np.isfinite(samples).all():
        raise ValueError('nonfinite bootstrap statistic')
    tolerance = 1e-12 * np.maximum(1., np.max(np.abs(samples), axis=0))
    if np.any(np.ptp(samples, axis=0) <= tolerance):
        raise ValueError('nonvarying primary bootstrap distribution; inference unavailable')
    raw = (1 + (np.abs(samples - point) >= np.abs(point)).sum(axis=0)) / (len(samples) + 1)
    return holm(raw.reshape(-1)).reshape(2, 2)


def bootstrap(rows, *, draws=1000, seed=95):
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 100:
        raise ValueError('at least 100 draws required')
    rows, months, groups, cutoffs = design(rows)
    weights = {game: 1 for games in groups.values() for game in games}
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
    adjusted = guarded_pvalues(point[:, 0, :], sample[:, :, 0, :])
    return {'point': point, 'ci95': np.quantile(sample, [.025, .975], axis=0),
            'p_holm_primary': adjusted, 'attempted': draws, 'failed': failures,
            'game_counts': {str(k): len(v) for k, v in groups.items()},
            'primary_order': [(family, metric) for family in ('fatigue_x_streak', 'matchup_x_side')
                              for metric in ('brier', 'log_loss')]}

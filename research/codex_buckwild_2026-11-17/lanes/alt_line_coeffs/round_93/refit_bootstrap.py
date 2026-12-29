"""Synthetic-only training-game refit uncertainty; no data access or CLI."""
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit, logit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_92'))
from walkforward import FAMILIES, _fit, paired_losses, validate


def _sample_games(groups, rng):
    """Each sampled index takes a whole game, including repeated selections."""
    return [r for i in rng.integers(0, len(groups), size=len(groups)) for r in groups[i]]


def _evaluate(fit, test, family):
    beta, mean, std = fit
    preds = []
    for r in test:
        sign = 1 if r['side'] == 'YES' else -1
        p = expit(logit(r['base_p']) + sign * beta * (r[family] - mean) / std)
        preds.append({'game_id': r['game_id'], 'y': r['y'],
                      'base_p': r['base_p'], 'candidate_p': p})
    losses = np.asarray([x[1:] for x in paired_losses(preds)])
    return np.array([beta, beta / std, losses[:, 0].mean(), losses[:, 1].mean()])


def training_refit_interval(rows, family, fold, *, draws=1000, seed=93):
    """Percentile intervals for a fixed eval fold; not a full OOS CI."""
    if family not in FAMILIES or not isinstance(draws, int) or isinstance(draws, bool) or draws < 100:
        raise ValueError('invalid family or fewer than 100 bootstrap draws')
    rows = validate(rows)
    test = [r for r in rows if r['fold'] == fold]
    if not test:
        raise ValueError('empty evaluation fold')
    cutoff = min(r['decision_at'] for r in test)
    test_games = {r['game_id'] for r in test}
    train = [r for r in rows if r['fold'] < fold and r['decision_at'] < cutoff
             and r['label_known_at'] < cutoff and r['game_id'] not in test_games]
    game_rows = defaultdict(list)
    for row in train:
        game_rows[row['game_id']].append(row)
    if len(game_rows) < 2:
        raise ValueError('at least two training games required')
    # Sorting makes sampling reproducible regardless of source row order.
    groups = [game_rows[key] for key in sorted(game_rows)]
    original_fit = _fit(train, family)
    if original_fit is None:
        raise ValueError('training feature has no variation')
    point = _evaluate(original_fit, test, family)
    rng, samples, failed = np.random.default_rng(seed), [], 0
    for _ in range(draws):
        sample = _sample_games(groups, rng)
        try:
            fit = _fit(sample, family)
            if fit is None:
                failed += 1
                continue
            samples.append(_evaluate(fit, test, family))
        except (RuntimeError, FloatingPointError):
            failed += 1
    if failed / draws > 0.05:
        raise ValueError(f'{failed}/{draws} failed bootstrap draws exceed 5%')
    intervals = np.quantile(np.asarray(samples), [0.025, 0.975], axis=0)
    names = ('beta_standardized', 'beta_raw', 'delta_brier', 'delta_log_loss')
    return {'fold': fold, 'family': family, 'train_games': len(groups),
            'train_rows': len(train), 'eval_games': len(test_games), 'eval_rows': len(test),
            'attempted_draws': draws, 'failed_draws': failed,
            'statistics': {name: {'estimate': float(point[i]),
                                  'ci95': [float(intervals[0, i]), float(intervals[1, i])]}
                           for i, name in enumerate(names)}}

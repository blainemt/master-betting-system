"""Pure walk-forward machinery; no dataset, ledger, prices or command-line access.

For fabricated tests only. A real look requires separate protocol and authorization.
"""
from collections import defaultdict
from datetime import datetime, timezone
import math

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit

FAMILIES = ('coaching', 'fatigue', 'streak', 'matchup')


def timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def validate(rows):
    """Normalize in memory, require fixed numeric features and same-month games."""
    out, leg_ids, game_folds = [], set(), {}
    for row in rows:
        leg, game = row['leg_id'], row['game_id']
        if not isinstance(leg, str) or not leg.strip() or not isinstance(game, str) or not game.strip() or leg in leg_ids:
            raise ValueError('empty or duplicate identifier')
        leg_ids.add(leg)
        at, known = timestamp(row['decision_at']), timestamp(row['label_known_at'])
        if known < at:
            raise ValueError('label cannot be known before decision')
        fold = (at.year, at.month)  # UTC folds; all times normalized to UTC.
        if game in game_folds and game_folds[game] != fold:
            raise ValueError('a game spans evaluation folds')
        game_folds[game] = fold
        side, y, p = row['side'], row['y'], row['base_p']
        if side not in ('YES', 'NO') or isinstance(y, bool) or y not in (0, 1):
            raise ValueError('invalid side or outcome')
        if isinstance(p, bool) or not math.isfinite(float(p)) or not 0 < float(p) < 1:
            raise ValueError('base probability must lie strictly inside (0,1)')
        features = {}
        for family in FAMILIES:
            x = row[family]
            if isinstance(x, bool) or not math.isfinite(float(x)):
                raise ValueError('finite numeric feature required')
            features[family] = float(x)
        out.append(dict(leg_id=leg, game_id=game, decision_at=at, label_known_at=known,
                        fold=fold, side=side, y=int(y), base_p=float(p), **features))
    return out


def _fit(train, family):
    values = np.array([r[family] for r in train], dtype=float)
    mean, std = values.mean(), values.std()
    if len(train) < 2 or std <= 1e-12:
        return None
    x = (values - mean) / std
    sign = np.array([1 if r['side'] == 'YES' else -1 for r in train])
    offsets = logit(np.array([r['base_p'] for r in train]))
    y = np.array([r['y'] for r in train])
    def objective(beta):
        z = offsets + sign * x * beta
        return np.mean(np.logaddexp(0, z) - y * z) + 0.005 * beta * beta
    result = minimize_scalar(objective, bounds=(-40, 40), method='bounded',
                             options={'xatol': 1e-10, 'maxiter': 1000})
    if not result.success or not math.isfinite(result.x) or abs(result.x) > 39.99:
        raise RuntimeError('logistic fit failed or hit coefficient bound')
    return float(result.x), float(mean), float(std)


def walkforward(rows):
    rows = validate(rows)
    predictions = {family: [] for family in FAMILIES}
    folds = sorted({r['fold'] for r in rows})
    for fold in folds[1:]:
        test = [r for r in rows if r['fold'] == fold]
        cutoff = min(r['decision_at'] for r in test)
        test_games = {r['game_id'] for r in test}
        train = [r for r in rows if r['fold'] < fold and r['decision_at'] < cutoff
                 and r['label_known_at'] < cutoff and r['game_id'] not in test_games]
        for family in FAMILIES:
            fit = _fit(train, family)
            if fit is None:
                continue
            beta, mean, std = fit
            for row in test:
                sign = 1 if row['side'] == 'YES' else -1
                p = float(expit(logit(row['base_p']) + sign * beta * (row[family] - mean) / std))
                predictions[family].append(dict(leg_id=row['leg_id'], game_id=row['game_id'],
                    fold=fold, y=row['y'], base_p=row['base_p'], candidate_p=p,
                    beta=beta, train_mean=mean, train_std=std, train_n=len(train)))
    return predictions


def paired_losses(predictions):
    """Per-row Brier and log-loss differences: candidate minus baseline."""
    out = []
    for r in predictions:
        y = r['y']
        b = np.clip(r['base_p'], 1e-12, 1 - 1e-12)
        p = np.clip(r['candidate_p'], 1e-12, 1 - 1e-12)
        brier = (p-y)**2 - (b-y)**2
        ll = -(y*np.log(p) + (1-y)*np.log1p(-p)) + (y*np.log(b) + (1-y)*np.log1p(-b))
        out.append((r['game_id'], float(brier), float(ll)))
    return out


def clustered_stats(losses, *, metric, draws=2000, seed=92):
    if metric not in (1, 2) or draws < 1:
        raise ValueError('invalid metric or bootstrap count')
    groups = defaultdict(list)
    for row in losses:
        groups[row[0]].append(row[metric])
    if len(groups) < 2:
        raise ValueError('at least two games required for clustering')
    sums = np.array([sum(v) for v in groups.values()])
    sizes = np.array([len(v) for v in groups.values()])
    rng = np.random.default_rng(seed)
    # Limit temporary index/lookup arrays even for a large number of games.
    samples = np.empty(draws)
    batch = max(1, min(draws, 250_000 // len(groups)))
    for start in range(0, draws, batch):
        stop = min(draws, start + batch)
        indexes = rng.integers(0, len(groups), size=(stop - start, len(groups)))
        samples[start:stop] = sums[indexes].sum(axis=1) / sizes[indexes].sum(axis=1)
    lo, hi = np.quantile(samples, [0.025, 0.975])
    pv = min(1.0, 2 * min((np.count_nonzero(samples <= 0) + 1) / (draws + 1),
                           (np.count_nonzero(samples >= 0) + 1) / (draws + 1)))
    return {'delta': float(sums.sum()/sizes.sum()), 'ci95': [float(lo), float(hi)],
            'p_two_sided': float(pv), 'games': len(groups), 'rows': int(sizes.sum())}


def holm(pvalues):
    p = np.asarray(pvalues, dtype=float)
    if p.ndim != 1 or not np.all(np.isfinite(p)) or np.any((p < 0) | (p > 1)):
        raise ValueError('invalid p-values')
    order = np.argsort(p, kind='stable')
    result = np.empty(len(p))
    high = 0.0
    for rank, i in enumerate(order):
        high = max(high, (len(p) - rank) * p[i])
        result[i] = min(1.0, high)
    return result.tolist()


def summarize(predictions, *, draws=2000, seed=92):
    result, ps, keys = {}, [], []
    for family in FAMILIES:
        losses = paired_losses(predictions[family])
        result[family] = {}
        for label, metric in (('brier', 1), ('log_loss', 2)):
            stats = clustered_stats(losses, metric=metric, draws=draws, seed=seed)
            result[family][label] = stats
            keys.append((family, label))
            ps.append(stats['p_two_sided'])
    for (family, metric), adjusted in zip(keys, holm(ps)):
        result[family][metric]['p_holm'] = adjusted
    return result

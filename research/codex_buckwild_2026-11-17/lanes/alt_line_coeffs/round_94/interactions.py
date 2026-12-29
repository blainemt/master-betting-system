"""Synthetic-only nested interaction experiments; no I/O, prices or ledger access."""
from collections import defaultdict
from datetime import datetime, timezone
import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

FEATURES = ('fatigue', 'streak', 'matchup')
FAMILIES = ('fatigue_x_streak', 'matchup_x_side')


def timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def validate(rows):
    result, ids, games, pairs = [], set(), {}, {}
    for r in rows:
        leg, game, contract = r['leg_id'], r['game_id'], r['contract_id']
        if not all(isinstance(x, str) and x.strip() for x in (leg, game, contract)) or leg in ids:
            raise ValueError('invalid or duplicate identifier')
        ids.add(leg)
        at, known, feature_at = map(timestamp, (r['decision_at'], r['label_known_at'], r['feature_known_at']))
        if known < at or feature_at > at:
            raise ValueError('late feature or early label')
        fold = (at.year, at.month)
        if game in games and games[game] != fold:
            raise ValueError('game crosses folds')
        games[game] = fold
        side, y, p = r['side'], r['y'], r['base_p']
        if side not in ('YES', 'NO') or isinstance(y, bool) or y not in (0, 1):
            raise ValueError('invalid side or outcome')
        if isinstance(p, bool) or not math.isfinite(float(p)) or not 0 < float(p) < 1:
            raise ValueError('invalid probability')
        features = {}
        for k in FEATURES:
            x = r[k]
            if isinstance(x, bool) or not math.isfinite(float(x)):
                raise ValueError('invalid feature')
            features[k] = float(x)
        normalized = dict(leg_id=leg, game_id=game, contract_id=contract, decision_at=at,
                          label_known_at=known, feature_known_at=feature_at, fold=fold,
                          side=side, y=int(y), base_p=float(p), **features)
        pair = pairs.setdefault(contract, {})
        if side in pair:
            raise ValueError('duplicate contract side')
        pair[side] = normalized
        result.append(normalized)
    for pair in pairs.values():
        if len(pair) == 2:
            a, b = pair['YES'], pair['NO']
            if (a['game_id'] != b['game_id'] or a['decision_at'] != b['decision_at']
                or a['label_known_at'] != b['label_known_at']
                or a['feature_known_at'] != b['feature_known_at']
                or a['y'] + b['y'] != 1 or abs(a['base_p'] + b['base_p'] - 1) > 1e-10
                or any(a[k] != b[k] for k in FEATURES)):
                raise ValueError('inconsistent paired contract')
    return result


def scale(train):
    if not train:
        raise ValueError('no training data')
    values = np.array([[r[k] for k in FEATURES] for r in train])
    mean, sd = values.mean(axis=0), values.std(axis=0)
    if np.any(sd <= 1e-12):
        raise ValueError('constant training feature')
    return mean, sd


def matrix(rows, family, mean, sd, candidate):
    if family not in FAMILIES:
        raise ValueError('unknown interaction')
    x = (np.array([[r[k] for k in FEATURES] for r in rows]) - mean) / sd
    sign = np.array([1. if r['side'] == 'YES' else -1. for r in rows])
    if family == 'fatigue_x_streak':
        cols = [sign*x[:, 0], sign*x[:, 1]]
        if candidate:
            cols.append(sign*x[:, 0]*x[:, 1])
    else:
        cols = [sign*x[:, 2]]
        if candidate:
            cols.append(x[:, 2])
    return np.column_stack(cols)


def predict(rows, family, mean, sd, beta, candidate):
    design = matrix(rows, family, mean, sd, candidate)
    if np.asarray(beta).shape != (design.shape[1],):
        raise ValueError('coefficient shape mismatch')
    return expit(logit(np.array([r['base_p'] for r in rows])) + design @ beta)


def fit(rows, family, mean, sd, candidate):
    x = matrix(rows, family, mean, sd, candidate)
    offsets = logit(np.array([r['base_p'] for r in rows]))
    y = np.array([r['y'] for r in rows])
    def objective(beta):
        z = offsets + x @ beta
        value = np.mean(np.logaddexp(0, z) - y*z) + .005*np.dot(beta, beta)
        gradient = x.T @ (expit(z)-y)/len(y) + .01*beta
        return value, gradient
    result = minimize(objective, np.zeros(x.shape[1]), jac=True, method='BFGS',
                      options={'gtol': 1e-9, 'maxiter': 1000})
    if not result.success and np.linalg.norm(result.jac) > 1e-7:
        raise RuntimeError('interaction optimization failed')
    if not np.all(np.isfinite(result.x)):
        raise RuntimeError('nonfinite coefficients')
    return result.x


def walkforward(rows):
    rows = validate(rows)
    predictions = {f: [] for f in FAMILIES}
    for fold in sorted({r['fold'] for r in rows})[1:]:
        test = [r for r in rows if r['fold'] == fold]
        cutoff = min(r['decision_at'] for r in test)
        train = [r for r in rows if r['fold'] < fold and r['label_known_at'] < cutoff]
        mean, sd = scale(train)
        for family in FAMILIES:
            b0 = fit(train, family, mean, sd, False)
            b1 = fit(train, family, mean, sd, True)
            p0 = predict(test, family, mean, sd, b0, False)
            p1 = predict(test, family, mean, sd, b1, True)
            for r, a, b in zip(test, p0, p1):
                predictions[family].append(dict(leg_id=r['leg_id'], contract_id=r['contract_id'],
                    game_id=r['game_id'], side=r['side'], fold=fold, y=r['y'], base_p=r['base_p'],
                    nested_p=float(a), candidate_p=float(b), baseline_beta=b0.tolist(),
                    candidate_beta=b1.tolist(), train_mean=mean.tolist(), train_sd=sd.tolist(),
                    train_rows=len(train)))
    return predictions


def pair_incoherence(predictions):
    groups = defaultdict(dict)
    for row in predictions:
        sides = groups[row['contract_id']]
        if row['side'] in sides:
            raise ValueError('duplicate predicted side')
        sides[row['side']] = row
    gaps = [pair['YES']['candidate_p'] + pair['NO']['candidate_p'] - 1
            for pair in groups.values() if set(pair) == {'YES', 'NO'}]
    return {'paired_contracts': len(gaps),
            'max_abs_probability_sum_error': max(map(abs, gaps)) if gaps else None}

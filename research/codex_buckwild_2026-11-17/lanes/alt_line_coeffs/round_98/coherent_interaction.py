"""Synthetic-only coherent binary-event interaction; no data or file access."""
from datetime import datetime, timezone
import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit


def timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def canonicalize(rows):
    contracts, leg_ids, games, sides = {}, set(), {}, set()
    for r in rows:
        leg, game, contract = (r[k] for k in ('leg_id', 'game_id', 'contract_id'))
        if any(not isinstance(v, str) or not v.strip() for v in (leg, game, contract)) or leg in leg_ids:
            raise ValueError('invalid or duplicate identifier')
        leg_ids.add(leg)
        side = r['side']
        if side not in ('YES', 'NO') or (contract, side) in sides:
            raise ValueError('invalid or duplicate contract side')
        sides.add((contract, side))
        at, feature_at, label_at = (timestamp(r[k]) for k in ('decision_at', 'feature_known_at', 'label_known_at'))
        if feature_at > at or label_at < at:
            raise ValueError('feature or label timing invalid')
        fold = at.year, at.month
        if game in games and games[game] != fold:
            raise ValueError('game crosses folds')
        games[game] = fold
        y, p, matchup = r['y'], r['base_p'], r['matchup']
        if isinstance(y, bool) or y not in (0, 1):
            raise ValueError('binary outcome required')
        if any(isinstance(x, bool) or not math.isfinite(float(x)) for x in (p, matchup)) or not 0 < float(p) < 1:
            raise ValueError('invalid probability or matchup')
        row = dict(contract_id=contract, game_id=game, decision_at=at,
                   feature_known_at=feature_at, label_known_at=label_at, fold=fold,
                   yes_y=int(y if side == 'YES' else 1-y),
                   yes_p=float(p if side == 'YES' else 1-p), matchup=float(matchup))
        if contract in contracts:
            old = contracts[contract]
            if any(old[k] != row[k] for k in row if k != 'yes_p') or not math.isclose(old['yes_p'], row['yes_p'], rel_tol=0, abs_tol=1e-12):
                raise ValueError('inconsistent complementary sides')
        else:
            contracts[contract] = row
    return list(contracts.values())


def scale(rows):
    if not rows:
        raise ValueError('empty training data')
    x = np.array([r['matchup'] for r in rows], dtype=float)
    mean, sd = float(x.mean()), float(x.std())
    if sd <= 1e-12:
        raise ValueError('constant training matchup')
    return mean, sd


def matrix(rows, mean, sd, candidate):
    if not math.isfinite(mean) or not math.isfinite(sd) or sd <= 1e-12:
        raise ValueError('invalid scale')
    x = (np.array([r['matchup'] for r in rows]) - mean) / sd
    if candidate:
        orientation = np.sign(np.array([r['yes_p'] for r in rows]) - .5)
        return np.column_stack((x, x*orientation))
    return x[:, None]


def predict_yes(rows, mean, sd, beta, candidate):
    x = matrix(rows, mean, sd, candidate)
    beta = np.asarray(beta, dtype=float)
    if beta.shape != (x.shape[1],) or not np.all(np.isfinite(beta)):
        raise ValueError('invalid coefficients')
    p = expit(logit(np.array([r['yes_p'] for r in rows])) + x @ beta)
    if not np.all(np.isfinite(p)) or np.any((p <= 0) | (p >= 1)):
        raise ValueError('non-interior prediction')
    return p


def fit(rows, mean, sd, candidate):
    x = matrix(rows, mean, sd, candidate)
    offset = logit(np.array([r['yes_p'] for r in rows]))
    y = np.array([r['yes_y'] for r in rows])
    def objective(beta):
        z = offset + x @ beta
        return (np.mean(np.logaddexp(0, z) - y*z) + .005*np.dot(beta, beta),
                x.T @ (expit(z)-y)/len(y) + .01*beta)
    result = minimize(objective, np.zeros(x.shape[1]), jac=True, method='BFGS', options={'gtol': 1e-9, 'maxiter': 1000})
    if not np.all(np.isfinite(result.x)) or not np.all(np.isfinite(result.jac)) or (not result.success and np.linalg.norm(result.jac) > 1e-7):
        raise RuntimeError('optimization failed')
    return result.x


def walkforward(rows):
    contracts = canonicalize(rows)
    months = sorted({r['fold'] for r in contracts})
    if len(months) < 2:
        raise ValueError('at least two months required')
    result = {}
    for month in months[1:]:
        test = [r for r in contracts if r['fold'] == month]
        cutoff = min(r['decision_at'] for r in test)
        train = [r for r in contracts if r['fold'] < month and r['label_known_at'] < cutoff]
        mean, sd = scale(train)
        beta0, beta1 = fit(train, mean, sd, False), fit(train, mean, sd, True)
        p0, p1 = predict_yes(test, mean, sd, beta0, False), predict_yes(test, mean, sd, beta1, True)
        for r, a, b in zip(test, p0, p1):
            result[r['contract_id']] = dict(fold=month, game_id=r['game_id'], yes_nested=float(a),
                yes_candidate=float(b), train_contracts=len(train), train_mean=mean, train_sd=sd,
                baseline_beta=beta0.tolist(), candidate_beta=beta1.tolist())
    out = []
    for original in rows:
        if original['contract_id'] in result:
            x = result[original['contract_id']]
            yes = original['side'] == 'YES'
            out.append(dict(leg_id=original['leg_id'], contract_id=original['contract_id'], side=original['side'],
                nested_p=x['yes_nested'] if yes else 1-x['yes_nested'],
                candidate_p=x['yes_candidate'] if yes else 1-x['yes_candidate'],
                **{k:v for k, v in x.items() if k not in ('yes_nested','yes_candidate')}))
    return out

"""In-memory clock-model comparison; no data loading or deployment code.

Callers are responsible for legal sample selection, source custody and look
registration. This illustrative harness has only been verified on fake data.
"""
from collections import Counter, defaultdict
from datetime import date
from math import isfinite

import numpy as np
from sklearn.linear_model import LogisticRegression


def _validated(rows):
    result, games, seen = [], {}, set()
    for source in rows:
        row = dict(source)
        game, state, day, y = (row.get(k) for k in ('game_id', 'state_id', 'date', 'home_win'))
        if not isinstance(game, str) or not game or not isinstance(state, str) or not state:
            raise ValueError('game_id and state_id must be nonempty strings')
        if (game, state) in seen:
            raise ValueError('duplicate state in game')
        seen.add((game, state))
        try:
            if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
                raise ValueError('invalid ISO date')
        except (TypeError, ValueError) as exc:
            raise ValueError('invalid ISO date') from exc
        if isinstance(y, bool) or y not in (0, 1):
            raise ValueError('outcome must be binary')
        identity = (day, y)
        if game in games and games[game] != identity:
            raise ValueError('game has inconsistent date or outcome')
        games[game] = identity
        for key in ('score_diff', 'seconds_remaining', 'home_possession', 'period', 'home_spread'):
            v = row.get(key)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not isfinite(v):
                raise ValueError('invalid ' + key)
        if row['home_possession'] not in (0, 1) or row['period'] not in (1, 2, 3, 4):
            raise ValueError('invalid period or possession')
        t, q = row['seconds_remaining'], row['period']
        if not 3600 - 900*q <= t <= 4500 - 900*q:
            raise ValueError('clock inconsistent with period')
        result.append(row)
    if not result:
        raise ValueError('no rows')
    return result


def _features(row, clock):
    margin, spread = row['score_diff']/14.0, row['home_spread']/14.0
    # Baseline already knows possession and period; only time and its
    # interactions are added. Fixed scaling avoids fitting a global scaler.
    base = [margin, row['home_possession'], spread] + [int(row['period'] == q) for q in (2, 3, 4)]
    t = row['seconds_remaining']/3600.0
    return base + ([t, margin*t, spread*t] if clock else [])


def _weights(rows):
    counts = Counter(row['game_id'] for row in rows)
    # Every game contributes weight one, regardless of its number of states.
    return np.array([1.0/counts[row['game_id']] for row in rows])


def walk_forward(rows, *, min_train_games=20, regularization_c=1.0):
    rows = _validated(rows)
    if min_train_games < 2 or not isfinite(regularization_c) or regularization_c <= 0:
        raise ValueError('invalid training configuration')
    predictions, folds = [], []
    for day in sorted({r['date'] for r in rows}):
        train = [r for r in rows if r['date'] < day]
        test = [r for r in rows if r['date'] == day]
        if len({r['game_id'] for r in train}) < min_train_games or len({r['home_win'] for r in train}) < 2:
            continue
        fold = {'test_date': day, 'train_games': sorted({r['game_id'] for r in train}),
                'test_games': sorted({r['game_id'] for r in test})}
        models = []
        for clock in (False, True):
            model = LogisticRegression(C=regularization_c, max_iter=2000, solver='lbfgs')
            model.fit([_features(r, clock) for r in train], [r['home_win'] for r in train],
                      sample_weight=_weights(train))
            models.append(model)
        for row in test:
            probs = [float(m.predict_proba([_features(row, clock)])[0, 1])
                     for m, clock in zip(models, (False, True))]
            predictions.append({'game_id': row['game_id'], 'state_id': row['state_id'],
                                'date': day, 'home_win': row['home_win'],
                                'no_clock': probs[0], 'clock': probs[1]})
        folds.append(fold)
    return predictions, folds


def _holm(pvalues):
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    out, running = [0.0]*len(order), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(order)-rank)*pvalues[i]))
        out[i] = running
    return out


def compare(predictions, *, draws=5000, seed=27894):
    if not isinstance(draws, int) or draws < 100:
        raise ValueError('at least 100 bootstrap draws required')
    groups, ids = defaultdict(list), set()
    for row in predictions:
        game, state, day, y = (row.get(k) for k in ('game_id', 'state_id', 'date', 'home_win'))
        if not game or not state or (game, state) in ids or isinstance(y, bool) or y not in (0, 1):
            raise ValueError('invalid prediction identity or outcome')
        ids.add((game, state))
        probs = [row.get('no_clock'), row.get('clock')]
        if any(isinstance(p, bool) or not isinstance(p, (int, float)) or not isfinite(p) or not 0 < p < 1 for p in probs):
            raise ValueError('invalid probability')
        if groups[game] and groups[game][0][:2] != (day, y):
            raise ValueError('inconsistent game')
        groups[game].append((day, y, probs))
    if len(groups) < 2:
        raise ValueError('at least two games required')
    values = []
    for game in sorted(groups):
        game_loss = []
        for _, y, probs in groups[game]:
            b = [(p-y)**2 for p in probs]
            l = [-y*np.log(p)-(1-y)*np.log1p(-p) for p in probs]
            game_loss.append([b[0], b[1], l[0], l[1]])
        values.append(np.mean(game_loss, axis=0))
    values = np.asarray(values)
    rng = np.random.default_rng(seed)
    sample = values[rng.integers(0, len(values), size=(draws, len(values)))].mean(axis=1)
    result, pvalues = {}, []
    for name, i in [('brier', 0), ('log_loss', 2)]:
        baseline, candidate = values[:, i].mean(), values[:, i+1].mean()
        delta = candidate-baseline
        boot_delta = sample[:, i+1]-sample[:, i]
        ci = np.quantile(boot_delta, [0.025, 0.975])
        # Centered bootstrap approximates the null distribution of the paired mean.
        p = (1+np.count_nonzero(np.abs(boot_delta-delta) >= abs(delta)))/(draws+1)
        result[name] = {'no_clock': float(baseline), 'clock': float(candidate),
                        'difference': float(delta), 'ci_95': ci.tolist()}
        pvalues.append(p)
    for name, adjusted in zip(('brier', 'log_loss'), _holm(pvalues)):
        result[name]['holm_p'] = adjusted
    return {'n_games': len(values), 'n_states': len(predictions), 'metrics': result}

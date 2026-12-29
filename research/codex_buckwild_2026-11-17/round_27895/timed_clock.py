"""Synthetic-only final-availability guard for the existing clock harness.

This is not a historical source loader or proof of timestamp provenance.
"""
from datetime import datetime, timedelta
import importlib.util
from pathlib import Path

from sklearn.linear_model import LogisticRegression


_PATH = Path(__file__).resolve().parent.parent / 'round_27894' / 'clock_harness.py'
_SPEC = importlib.util.spec_from_file_location('clock_harness_27894', _PATH)
_CLOCK = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_CLOCK)


def _utc(value, name):
    if not isinstance(value, str):
        raise ValueError('invalid ' + name)
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('invalid ' + name) from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError(name + ' must include a UTC offset')
    return parsed


def walk_forward(rows, *, min_train_games=20, regularization_c=1.0):
    """Fit on earlier-date games finalized before the day's first observation.

    Both models and all test states use the same conservative cutoff per date.
    The caller must authenticate all actual event and receipt timestamps.
    """
    rows = _CLOCK._validated(rows)
    if min_train_games < 2 or not 0 < regularization_c < float('inf'):
        raise ValueError('invalid training configuration')
    metadata = {}
    for row in rows:
        kickoff = _utc(row.get('kickoff_at'), 'kickoff')
        observed = _utc(row.get('observed_at'), 'observation')
        final = _utc(row.get('final_available_at'), 'final availability')
        if kickoff.date().isoformat() != row['date'] or not kickoff <= observed < final:
            raise ValueError('inconsistent kickoff, observation, date or final')
        identity = (kickoff, final)
        if row['game_id'] in metadata and metadata[row['game_id']] != identity:
            raise ValueError('inconsistent game timing')
        metadata[row['game_id']] = identity
        row['_observed'] = observed
        row['_final'] = final

    predictions, folds = [], []
    for day in sorted({row['date'] for row in rows}):
        test = [row for row in rows if row['date'] == day]
        cutoff = min(row['_observed'] for row in test)
        train = [row for row in rows if row['date'] < day and row['_final'] < cutoff]
        train_games = sorted({row['game_id'] for row in train})
        if len(train_games) < min_train_games or len({row['home_win'] for row in train}) < 2:
            continue
        models = []
        for clock in (False, True):
            model = LogisticRegression(C=regularization_c, max_iter=2000, solver='lbfgs')
            model.fit([_CLOCK._features(row, clock) for row in train],
                      [row['home_win'] for row in train],
                      sample_weight=_CLOCK._weights(train))
            models.append(model)
        for row in test:
            probs = [float(model.predict_proba([_CLOCK._features(row, clock)])[0, 1])
                     for model, clock in zip(models, (False, True))]
            predictions.append({key: row[key] for key in ('game_id', 'state_id', 'date', 'home_win')}
                               | {'no_clock': probs[0], 'clock': probs[1]})
        folds.append({'test_date': day, 'cutoff': cutoff.isoformat(),
                      'train_games': train_games,
                      'test_games': sorted({row['game_id'] for row in test})})
    return predictions, folds


compare = _CLOCK.compare

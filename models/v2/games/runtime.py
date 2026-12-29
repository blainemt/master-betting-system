"""Read-only exact-strike adapter for existing frozen NFL game estimators.

NBA/NHL artifacts remain retired. No market probability, pooling, fitting or
network access occurs here. Integer spread/total classifiers exclude pushes in
training, so those contracts are deliberately unsupported.
"""
from functools import lru_cache
from pathlib import Path
import math
import pickle

ART = Path(__file__).resolve().parent / 'artifacts'


@lru_cache(maxsize=3)
def artifact(market):
    with (ART / f'nfl_{market}.pkl').open('rb') as stream:
        return pickle.load(stream)


@lru_cache(maxsize=128)
def snapshot(date, home, away, neutral, market):
    import pandas as pd
    from .train_eval import load_games, features
    history = load_games('nfl', asof=date)
    history = history[history.date < date]
    # Require actual prior team coverage rather than scoring default priors.
    if not all(((history.home == t) | (history.away == t)).any() for t in (home, away)):
        return None
    dummy = dict(id='target', date=date, season=int(date[:4]), home=home,
                 away=away, hs=0., aws=0., neutral=neutral)
    frame = pd.concat([history, pd.DataFrame([dummy])], ignore_index=True)
    frame = frame.sort_values(['date', 'id']).reset_index(drop=True)
    return features(frame, 'nfl', artifact(market)['params']).iloc[[-1]].copy()


def probability(league, date, event, market, selection, line):
    if league != 'nfl' or market not in ('ML', 'SPREAD', 'TOTAL'):
        return None
    if selection not in (('over', 'under') if market == 'TOTAL' else ('home', 'away')):
        return None
    if market != 'ML' and (line is None or not math.isfinite(float(line)) or float(line).is_integer()):
        return None
    aliases = {'LAR': 'LA', 'WSH': 'WAS', 'JAC': 'JAX'}
    home, away = (aliases.get(event.get(k), event.get(k)) for k in ('home_abbr', 'away_abbr'))
    if not home or not away or home == away:
        return None
    key = {'ML': 'h2h', 'SPREAD': 'spreads', 'TOTAL': 'totals'}[market]
    a = artifact(key)
    one = snapshot(date, home, away, bool(event.get('neutral', False)), key)
    if one is None:
        return None
    one = one.copy()
    one['line'] = 0. if market == 'ML' else float(line) * (-1 if market == 'SPREAD' and selection == 'away' else 1)
    chosen = a['chosen']
    if chosen == 'elo':
        p = float(one.elo_p.iloc[0]) if market == 'ML' else float(a['elo_link'].predict_proba(one[a['elo_cols']])[0, 1])
    else:
        models = list(a['models'].values()) if chosen == 'ensemble' else [a['models'][chosen]]
        p = sum(float(m.predict_proba(one[a['cols']])[0, 1]) for m in models) / len(models)
    if selection in ('away', 'under'):
        p = 1 - p
    if not math.isfinite(p) or not 0 <= p <= 1:
        return None
    return dict(prob=p, version=f'v2-games-frozen:nfl:{key}:{chosen}',
                features_asof=str(one.features_asof.iloc[0]),
                note='Existing frozen selected estimator; exact threshold; prior cached nfldata results only; no market blend. Historical model validation is not a profitability guarantee.')

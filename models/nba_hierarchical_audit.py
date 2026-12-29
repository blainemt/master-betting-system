"""Independent date-safe NBA hierarchical challenger. Prediction has no I/O.

Frozen position/usage/3PA archetypes, current/last-season per-minute rates,
recent-start minutes, and separate attempt/accuracy projections for threes.
Kept separate from concurrently developed models and the active policy.
"""
from collections import defaultdict
import math
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, poisson

VERSION = 'nba-hierarchical-attempts-audit-2026-11-02-v1'
STATS = ('points', 'rebounds', 'assists', 'threes', 'pra')
MARKETS = dict(zip(('player_points', 'player_rebounds', 'player_assists',
                   'player_threes', 'player_points_rebounds_assists'), STATS))


def season_year(day):
    return int(day[:4]) - (int(day[5:7]) < 8)


def value(row, stat):
    return sum(row[k] for k in ('points', 'rebounds', 'assists')) if stat == 'pra' else row[stat]


def rate(rows, stat):
    return sum(value(r, stat) for r in rows) / sum(r['minutes'] for r in rows)


def role_key(rows, position):
    if len(rows) < 3:
        return (position, None, None)
    rows = rows[-10:]
    used = sum(r['fga'] + .44*r['fta'] + r['turnovers'] for r in rows)
    usage = used / max(sum(r['minutes'] for r in rows), 1)
    known = [r for r in rows if r.get('three_attempts') is not None]
    tpa = sum(r['three_attempts'] for r in known) / sum(r['minutes'] for r in known) if known else None
    return (position, int(usage >= .4) + int(usage >= .6),
            None if tpa is None else int(tpa >= .08) + int(tpa >= .18))


def fit_roles(games, cutoff):
    histories = defaultdict(list)
    for game in games:
        if game['date'] < cutoff:
            for r in game['rows']:
                histories[(r['pid'], season_year(r['date']))].append(r)
    groups = defaultdict(list)
    for rows in histories.values():
        if len(rows) < 10 or sum(r['minutes'] for r in rows) < 150:
            continue
        pos, usage, tpa = role_key(rows, rows[-1]['position'])
        summary = {s: rate(rows, s) for s in STATS}
        known = [r for r in rows if r.get('three_attempts') is not None]
        if not known:
            continue
        attempts = sum(r['three_attempts'] for r in known)
        summary['three_attempts'] = attempts / sum(r['minutes'] for r in known)
        summary['three_pct'] = sum(r['threes'] for r in known)/attempts if attempts else 0.
        for key in ((pos, usage, tpa), (pos, usage, None), (pos, None, tpa), (pos, None, None)):
            groups[key].append(summary)
    roles = {}
    for key, members in groups.items():
        if len(members) >= 5 or key[1:] == (None, None):
            roles['|'.join(map(str, key))] = dict(
                n=len(members), **{s: float(np.mean([r[s] for r in members]))
                                  for s in (*STATS, 'three_attempts', 'three_pct')})
    if not all(f'{p}|None|None' in roles for p in ('G', 'F', 'C')):
        raise ValueError('Need role archetypes for G/F/C; no league-average fallback')
    return dict(version=VERSION, roles=roles, role_train_before=cutoff,
                prior_game_cap=20., new_player_prior_games=8., shooting_prior_attempts=80.)


def project(history, event_date, config, *, position=None, profile=None):
    """Use strict prior dates. Small history never establishes rookie status."""
    if config['role_train_before'] > event_date:
        raise ValueError('Role training includes forecast date')
    h = sorted(history, key=lambda r: (r['date'], str(r['gid'])))
    if any(r['date'] >= event_date for r in h):
        raise ValueError('History must be strictly before forecast date')
    if len({str(r['gid']) for r in h}) != len(h):
        raise ValueError('Duplicate player-game history')
    year = season_year(event_date)
    current = [r for r in h if season_year(r['date']) == year]
    previous = [r for r in h if season_year(r['date']) == year-1]
    pos = position or (h[-1]['position'] if h else None)
    if pos not in ('G', 'F', 'C'):
        raise ValueError('Position required for new player role prior')
    key = role_key(current or h[-10:], pos)
    keys = [key, (pos, key[1], None), (pos, None, key[2]), (pos, None, None)]
    role_id = next('|'.join(map(str, k)) for k in keys if '|'.join(map(str, k)) in config['roles'])
    prior = dict(config['roles'][role_id])
    prior_source = 'role_archetype:' + role_id
    if profile is not None:
        if not profile.get('asof') or profile['asof'] >= event_date or not profile.get('source'):
            raise ValueError('Profile requires strictly prior dated provenance')
        prior.update(profile['nba_rates'])
        prior_source = 'profile:' + profile['source']
    confidence = len(previous)/(len(previous)+8.) if previous else 0.
    for stat in ('points', 'rebounds', 'assists'):
        if previous:
            prior[stat] = confidence*rate(previous, stat)+(1-confidence)*prior[stat]
    prev_shots = [r for r in previous if r.get('three_attempts') is not None]
    if prev_shots:
        prev_tpa = sum(r['three_attempts'] for r in prev_shots)
        prior['three_attempts'] = confidence*(prev_tpa/sum(r['minutes'] for r in prev_shots))+(1-confidence)*prior['three_attempts']
        prior['three_pct'] = (sum(r['threes'] for r in prev_shots)+30*prior['three_pct'])/(prev_tpa+30)
    prior_games = min(config['prior_game_cap'], len(previous)) if previous else config['new_player_prior_games']
    weight = len(current)/(len(current)+prior_games)
    rates = {s: weight*rate(current, s)+(1-weight)*prior[s] if current else prior[s]
             for s in ('points', 'rebounds', 'assists')}
    recent = (current or previous or h)[-5:]
    starts = [r for r in recent if r['starter']]
    minute_rows = starts if recent and recent[-1]['starter'] and len(starts) >= 2 else recent
    weights = 2.**(-np.arange(len(minute_rows)-1, -1, -1)/3.)
    minutes = float(np.clip(np.average([r['minutes'] for r in minute_rows], weights=weights), 1, 42)) if minute_rows else 12.
    shots = [r for r in current if r.get('three_attempts') is not None]
    shot_weight = len(shots)/(len(shots)+prior_games)
    attempts = sum(r['three_attempts'] for r in shots)
    tpa_rate = shot_weight*(attempts/sum(r['minutes'] for r in shots))+(1-shot_weight)*prior['three_attempts'] if shots else prior['three_attempts']
    pct = (sum(r['threes'] for r in shots)+config['shooting_prior_attempts']*prior['three_pct'])/(attempts+config['shooting_prior_attempts'])
    pct = float(np.clip(pct, .02, .75))
    rates['threes'] = tpa_rate*pct
    means = {s: minutes*rates[s] for s in rates}
    means['pra'] = means['points']+means['rebounds']+means['assists']
    meta = dict(version=VERSION, history_current_n=len(current), history_previous_n=len(previous),
                history_total_n=len(h), nba_new_no_previous=not bool(previous), rookie=None,
                prior_source=('last_season_nba+' if previous else '')+prior_source,
                archetype=role_id, current_weight=weight, prior_equivalent_games=prior_games,
                projected_minutes=minutes, minute_source='recent_starts' if minute_rows is starts else 'recent_appearances',
                projected_three_attempts=minutes*tpa_rate, projected_three_pct=pct,
                three_attempts_history_n=len(shots), features_asof=h[-1]['date'] if h else None)
    return means, meta


def fit_dispersion(actual, means):
    y, mu = np.asarray(actual), np.maximum(means, .01)
    result = minimize_scalar(lambda a: -np.mean(nbinom.logpmf(y, 1/a, 1/(1+a*mu))),
                             bounds=(1e-6, 3.), method='bounded')
    return 0. if -np.mean(poisson.logpmf(y, mu)) <= result.fun else float(result.x)


def over_probability(mean, line, alpha):
    mu = np.maximum(mean, .000001)
    return nbinom.sf(np.floor(line), 1/alpha, 1/(1+alpha*mu)) if alpha else poisson.sf(np.floor(line), mu)


def export(mean, alpha):
    if mean <= 0:
        return dict(mean=0., pmf=[1.])
    end = int(nbinom.ppf(.9999999, 1/alpha, 1/(1+alpha*mean)) if alpha else poisson.ppf(.9999999, mean))
    p = nbinom.pmf(np.arange(end+1), 1/alpha, 1/(1+alpha*mean)) if alpha else poisson.pmf(np.arange(end+1), mean)
    p[-1] += 1.-float(p.sum())
    return dict(mean=float(mean), pmf=p.tolist(), family=VERSION,
                predictive_sd=float(math.sqrt(mean+alpha*mean**2)), uncertainty_validated=False)

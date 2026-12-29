"""Pregame intensity hypotheses. Research only; no service/network side effects.

Rivalry is a curated prior, never observed effort. All dynamic histories are
strictly earlier PT dates. Missing information stays missing. Target outcomes
must not be present in the schedule dictionary supplied to components().
"""
from datetime import date
import math
import os
import numpy as np

COMPONENTS = ['rivalry', 'division', 'national', 'playoff', 'revenge', 'series', 'close']
GROUPS = {
    'historic': ['rivalry', 'division', 'national'],
    'meetings': ['playoff', 'revenge', 'series'],
    'close_interaction': ['close_intensity'],
    'role_interaction': ['star_intensity', 'bench_intensity'],
    'rate_exposure': ['exposure_sensitivity', 'rate_sensitivity'],
}
GROUPS['combined'] = list(dict.fromkeys(sum(GROUPS.values(), [])))


def enabled():
    return os.getenv('INTENSITY_LAYER', '0').strip().lower() in {'1', 'true', 'yes', 'on'}


def pt_date(timestamp):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('timezone-aware timestamp required')
    return t.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()


def decay(day, earlier, half_life=90):
    delta = (date.fromisoformat(day) - date.fromisoformat(earlier)).days
    if delta <= 0:
        raise ValueError('history must be strictly earlier PT date')
    return 2 ** (-delta / half_life)


def prior_mean(history, day, field, prior=0., strength=20):
    rows = [r for r in history if r['date'] < day and r.get(field) is not None]
    w = [decay(day, r['date']) for r in rows]
    return (sum(z * r[field] for z, r in zip(w, rows)) + strength * prior) / (sum(w) + strength)


def components(game, history, reference, cutoff=None):
    """Only schedule facts from target; prior results from strictly earlier days.

    Histories may include future/same-day rows: they are explicitly discarded.
    Home spread uses the conventional signed handicap (negative=favorite).
    Archived market/broadcast fields require separate availability certification.
    """
    day = cutoff or game['date']
    teams = frozenset([game['home'], game['away']])
    h = [r for r in history if r['date'] < day]
    pair = [r for r in h if frozenset([r['home'], r['away']]) == teams]
    pair.sort(key=lambda r: (r['date'], str(r['game'])))
    pairs = {frozenset(r['teams']): r['weight'] for r in reference['pairs']}
    groups = reference.get('divisions', [])
    division = next((1. for g in groups if teams.issubset(g)), 0.) if groups else None
    if game.get('conference_rival') is not None and not groups:
        division = float(game['conference_rival'])
    playoff = [r for r in pair if r.get('postseason') and 0 < game['season'] - r['season'] <= 3]
    # A series contributes once, not once for every game in that series.
    playoff_seasons = sorted(set(r['season'] for r in playoff))
    prev = pair[-1] if pair else None
    threshold = {'nba': 20, 'nhl': 4, 'nfl': 21, 'cfb': 28}[game['sport']]
    revenge = 0.
    if prev and prev.get('home_score') is not None and prev.get('away_score') is not None:
        revenge = float(abs(prev['home_score'] - prev['away_score']) >= threshold) * decay(day, prev['date'], 365)
    season_pair = [r for r in pair if r['season'] == game['season']]
    wins = {t: 0 for t in teams}
    for r in season_pair:
        if r.get('home_score') is None or r.get('away_score') is None:
            continue
        if r['home_score'] != r['away_score']:
            wins[r['home'] if r['home_score'] > r['away_score'] else r['away']] += 1
    # More prior competitive meetings, with 4-game prior; no target result.
    series = min(wins.values()) / (4 + max(wins.values()))
    spread = game.get('home_spread')
    scale = {'nba': 6, 'nhl': 1.5, 'nfl': 4, 'cfb': 7}[game['sport']]
    close = math.exp(-abs(spread) / scale) if spread is not None and math.isfinite(spread) else None
    c = dict(rivalry=float(pairs.get(teams, 0.)), division=division,
             national=game.get('national'), playoff=sum(0.5 ** (game['season'] - s) for s in playoff_seasons),
             revenge=revenge, series=series, close=close)
    # 3:1 neutral prior. No missing-field renormalization (avoids inflated scores).
    weights = dict(rivalry=.30, division=.10, national=.10, playoff=.15, revenge=.10, series=.10, close=.15)
    score = .25 * sum(weights[k] * (c[k] or 0.) for k in COMPONENTS)
    c.update(score=score, high=float(c['rivalry'] > 0 or c['division'] == 1 or c['national'] == 1),
             close_intensity=(close or 0.) * score,
             coverage=sum(c[k] is not None for k in COMPONENTS) / len(COMPONENTS),
             history_max=max((r['date'] for r in h), default=None),
             prior_meetings=len(pair), playoff_seasons=playoff_seasons,
             missing=[k for k in COMPONENTS if c[k] is None])
    total = game.get('market_total')
    c['implied_home'] = (total - spread) / 2 if total is not None and spread is not None else None
    c['implied_away'] = (total + spread) / 2 if total is not None and spread is not None else None
    return c


def role(history, day, sport, stat):
    """Lagged statistical role proxy, not announced lineup or measured usage."""
    h = [r for r in history if r['date'] < day][-40:]
    if not h:
        return 'unknown'
    if sport == 'nba':
        minutes = prior_mean(h, day, 'minutes', prior=24, strength=5)
        return 'star' if minutes >= 32 else ('bench' if minutes < 22 else 'regular')
    if sport == 'nhl':
        minutes = prior_mean(h, day, 'minutes', prior=16, strength=5)
        return 'star' if minutes >= 20 else ('bench' if minutes < 14 else 'regular')
    thresholds = {'pass_yds': (200, 60), 'rush_yds': (65, 20), 'reception_yds': (60, 20), 'receptions': (5, 2)}
    high, low = thresholds.get(stat, (60, 20))
    mean = prior_mean(h, day, 'full', prior=(high + low) / 2, strength=5)
    return 'star' if mean >= high else ('bench' if mean < low else 'regular')


def sensitivity(own, league, day, field):
    """Conditional log-ratio shrunk to league, then neutral. Fixed priors20/100."""
    def means(rows, strength, target):
        a = b = 0.; wa = wb = 0.
        for r in rows:
            if r['date'] >= day or r.get(field) is None:
                continue
            w = decay(day, r['date'])
            if r['high']:
                a += w * r[field]; wa += w
            else:
                b += w * r[field]; wb += w
        return math.log((a + strength * target + .01) / (wa + strength) / ((b + strength * target + .01) / (wb + strength))), min(wa, wb)
    h = [r for r in league if r['date'] < day and r.get(field) is not None]
    if not h:
        return 0.
    avg = prior_mean(h, day, field, prior=0., strength=1)
    league_ratio, ln = means(h, 100, avg)
    own_ratio, n = means(own, 20, avg)
    return float(np.clip((n * own_ratio + 20 * league_ratio * ln / (ln + 100)) / (n + 20), -.25, .25))


def annotate_research(leg, features, slate_date):
    """Diagnostic-only hook; enabling cannot change probability or eligibility."""
    out = dict(leg)
    if not enabled():
        return out
    if features.get('history_max') and features['history_max'] >= slate_date:
        raise ValueError('non-pregame intensity history')
    out['intensity_research'] = dict(features)
    return out

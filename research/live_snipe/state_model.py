"""NBA PBP state models and conservative, offline-only combo construction.

No Kalshi client, RFQ, order, account, or execution imports. Train with
research/codex_live_2026-11-03/evaluate.py. Predictions are research estimates;
the admission policy separately requires independently verified evidence.
"""
from collections import defaultdict
import math
import re

import numpy as np
from scipy.stats import nbinom
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.isotonic import IsotonicRegression

VERSION = 'nba-pbp-state-2026-11-03-v1'
RULE_ID = 'first-per-game-family-92-97-v1'
FIX = {'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}
STATS = ('pts', 'reb', 'ast', 'tpm')
BASE_RATES = np.array([.50, .20, .12, .065])
GAME_FEATURES = ('remaining', 'margin', 'pace', 'recent_pace', 'home_ppp', 'away_ppp',
                 'home_fouls', 'away_fouls', 'home_starters', 'away_starters', 'elapsed')
PLAYER_FEATURES = ('remaining', 'team_margin', 'pace', 'minutes', 'share', 'starter',
                   'on_floor', 'bench_duration', 'fouls', 'team_starters',
                   'prior_minutes', 'recent_minutes', 'period')


def clock_minutes(value):
    if ':' in str(value):
        m, s = str(value).split(':')
        return float(m) + float(s)/60
    return float(value)/60  # a bare ESPN displayClock is seconds, e.g. "0.0"


def elapsed(play):
    period = int(play['period']['number'])
    left = clock_minutes(play['clock']['displayValue'])
    return (period-1)*12 + 12-left if period <= 4 else 48+(period-5)*5+5-left


def roster(summary):
    """Identity/team/starter are pregame facts. Final stats are labels only."""
    result = {}
    for team in summary.get('boxscore', {}).get('players', []):
        team_id = str(team['team']['id'])
        for group in team.get('statistics', []):
            for a in group.get('athletes', []):
                if not a.get('athlete', {}).get('id'):
                    continue
                aid = str(a['athlete']['id'])
                result[aid] = dict(aid=aid, name=a['athlete']['displayName'],
                                   team_id=team_id, starter=bool(a.get('starter')))
    return result


def labels(summary):
    result = {}
    for team in summary.get('boxscore', {}).get('players', []):
        for group in team.get('statistics', []):
            for a in group.get('athletes', []):
                if not a.get('athlete', {}).get('id'):
                    continue
                values = dict(zip(group.get('keys', []), a.get('stats', [])))
                try:
                    minute = values['minutes']
                    minutes = (sum(float(v)/60**i for i, v in enumerate(minute.split(':')))
                               if ':' in minute else float(minute))
                    result[str(a['athlete']['id'])] = dict(
                        minutes=minutes, pts=int(values['points']), reb=int(values['rebounds']),
                        ast=int(values['assists']), tpm=int(values['threePointFieldGoalsMade-threePointFieldGoalsAttempted'].split('-')[0]))
                except (KeyError, ValueError):
                    pass
    return result


def replay(summary, cutoffs, priors=None):
    """Reconstruct state from PBP prefixes; no final box/score as predictors.

    The final roster supplies identifiers and pregame starter designation only.
    ESPN 'active' is deliberately ignored: it does not prove on-court status.
    priors must contain ONLY earlier-game observations, frozen before tipoff.
    """
    priors = priors or {}
    comp = summary['header']['competitions'][0]
    teams = {str(t['id']): FIX.get(t['team']['abbreviation'], t['team']['abbreviation'])
             for t in comp['competitors']}
    home = next(str(t['id']) for t in comp['competitors'] if t['homeAway'] == 'home')
    away = next(t for t in teams if t != home)
    identity = roster(summary)
    players = {aid: dict(p, minutes=0., pts=0, reb=0, ast=0, tpm=0, fouls=0,
                         on_floor=p['starter'], last_exit=0., recent_minutes=0.)
               for aid, p in identity.items()}
    floor = {aid for aid, p in players.items() if p['starter']}
    scores = {home: 0, away: 0}
    counts = {t: dict(fga=0, fta=0, oreb=0, tov=0, fouls=0) for t in teams}
    plays = []
    running = 0.
    for p in sorted(summary.get('plays', []), key=lambda p: int(p.get('sequenceNumber', 0))):
        # Source clocks occasionally go backwards (including delayed corrections).
        # Never accrue the same interval twice or move a later event into the past.
        running = max(running, elapsed(p))
        if running > max(cutoffs)+1e-8:
            break
        plays.append((running, p))
    snapshots, timeline = [], []
    previous, index, period, wall = 0., 0, 1, None
    intervals = []

    def advance(t):
        nonlocal previous
        dt = max(0., t-previous)
        if dt:
            intervals.append((previous, t, set(floor)))
        for aid in floor:
            players[aid]['minutes'] += dt
        previous = t

    for cutoff in sorted(cutoffs):
        if not 0 < cutoff < 48:
            raise ValueError('Only in-progress regulation cutoffs (0,48) are supported')
        while index < len(plays) and plays[index][0] <= cutoff+1e-8:
            t, p = plays[index]
            advance(t)
            new_period = int(p['period']['number'])
            if new_period != period:
                for ct in counts.values():
                    ct['fouls'] = 0
                period = new_period
            wall = p.get('wallclock', wall)
            scores[home], scores[away] = int(p.get('homeScore', scores[home])), int(p.get('awayScore', scores[away]))
            kind, text = p.get('type', {}).get('text', '').lower(), p.get('text', '').lower()
            aids = [str(a['athlete']['id']) for a in p.get('participants', []) if a.get('athlete', {}).get('id')]
            tid = str(p.get('team', {}).get('id', ''))
            first = players.get(aids[0]) if aids else None
            if 'substitution' in kind and len(aids) >= 2:
                incoming, outgoing = aids[:2]
                floor.discard(outgoing)
                if outgoing in players:
                    players[outgoing].update(on_floor=False, last_exit=t)
                if incoming in players:
                    floor.add(incoming)
                    players[incoming]['on_floor'] = True
            elif first is not None:
                if p.get('scoringPlay'):
                    first['pts'] += int(p.get('scoreValue') or 0)
                    if int(p.get('scoreValue') or 0) == 3:
                        first['tpm'] += 1
                    if 'assists)' in text and len(aids) >= 2 and aids[1] in players:
                        players[aids[1]]['ast'] += 1
                if 'rebound' in kind:
                    first['reb'] += 1
                if 'foul' in kind and 'turnover' not in kind and 'technical' not in kind and 'double' not in kind:
                    first['fouls'] += 1
            if tid in counts:
                ct = counts[tid]
                if p.get('shootingPlay') and 'free throw' not in kind:
                    ct['fga'] += 1
                if 'free throw' in kind:
                    ct['fta'] += 1
                if 'offensive rebound' in kind:
                    ct['oreb'] += 1
                if 'turnover' in kind:
                    ct['tov'] += 1
                if 'foul' in kind and 'turnover' not in kind and 'technical' not in kind:
                    ct['fouls'] += 1
            poss = sum(ct['fga']+.44*ct['fta']-ct['oreb']+ct['tov'] for ct in counts.values())/2
            timeline.append((t, poss))
            index += 1
        advance(cutoff)
        remaining = 48-cutoff
        # Period inferred from the requested clock, not any final status field.
        per = min(4, int(cutoff/12)+1)
        poss = sum(ct['fga']+.44*ct['fta']-ct['oreb']+ct['tov'] for ct in counts.values())/2
        old = next(((t, n) for t, n in reversed(timeline) if t <= cutoff-6), (0., 0.))
        pace = (poss+100/48*12)/(cutoff+12)*48
        recent = (poss-old[1]+100/48*6)/(cutoff-old[0]+6)*48
        starters = {t: sum(players[a]['starter'] for a in floor if players[a]['team_id'] == t) for t in teams}
        valid = all(sum(players[a]['team_id'] == t for a in floor) == 5 for t in teams)
        margin = scores[home]-scores[away]
        state = dict(event=str(summary['header']['id']), date=comp['date'], elapsed=cutoff,
                     remaining=remaining, period=per, scores=dict(scores), home=home, away=away,
                     teams=teams, margin=margin, pace=pace, recent_pace=recent,
                     home_ppp=(scores[home]+12*1.12)/(poss+12),
                     away_ppp=(scores[away]+12*1.12)/(poss+12),
                     home_fouls=counts[home]['fouls'], away_fouls=counts[away]['fouls'],
                     home_starters=starters[home], away_starters=starters[away],
                     lineup_valid=valid, wallclock=wall, players={})
        for aid, p in players.items():
            if p['minutes'] <= 0:
                continue
            prior = priors.get(aid, {})
            rate = np.array(prior.get('rates', BASE_RATES), dtype=float)
            current = np.array([p[s] for s in STATS])
            post_rate = (current+16*rate)/(p['minutes']+16)
            recent_minutes = sum(max(0., b-max(a, cutoff-6)) for a, b, ids in intervals if aid in ids and b > cutoff-6)
            row = dict(p, remaining=remaining, team_margin=margin if p['team_id'] == home else -margin,
                       pace=pace, share=p['minutes']/cutoff, bench_duration=0. if aid in floor else cutoff-p['last_exit'],
                       team_starters=starters[p['team_id']], prior_minutes=prior.get('minutes', 30. if p['starter'] else 16.),
                       recent_minutes=recent_minutes, period=per, rates=post_rate.tolist(),
                       prior_games=prior.get('games', 0))
            state['players'][aid] = row
        snapshots.append(state)
    return snapshots


def vector(state, fields):
    return [float(state[k]) for k in fields]


class StateModel:
    """Empirical conditional score/minute distributions, calibrated on later games.

    Each tree leaf samples whole historical home/away future-score pairs, keeping
    their dependence. Player futures integrate gamma-Poisson count uncertainty
    over an empirical minutes distribution, including observed zero minutes.
    """
    def __init__(self, trees=64):
        self.game = ExtraTreesRegressor(n_estimators=trees, min_samples_leaf=24,
                                        max_features=.85, n_jobs=2, random_state=713)
        self.minutes = ExtraTreesRegressor(n_estimators=trees, min_samples_leaf=32,
                                           max_features=.85, n_jobs=2, random_state=714)
        self.calibrators = {}

    @staticmethod
    def _leaves(forest, x):
        leaves = forest.apply(x)
        result = []
        for i in range(leaves.shape[1]):
            groups = defaultdict(list)
            for j, leaf in enumerate(leaves[:, i]):
                groups[int(leaf)].append(j)
            offsets = np.zeros(int(leaves[:, i].max())+1, dtype=np.int32)
            lengths = np.zeros_like(offsets)
            pool, offset = [], 0
            for key, donors in groups.items():
                offsets[key], lengths[key] = offset, len(donors)
                pool.extend(donors)
                offset += len(donors)
            result.append((offsets, lengths, np.asarray(pool, dtype=np.int32)))
        return result

    def fit(self, games, players):
        gx = np.array([vector(r, GAME_FEATURES) for r in games])
        self.game_y = np.array([r['future_score'] for r in games])
        self.game.fit(gx, self.game_y)
        self.game_leaves = self._leaves(self.game, gx)
        px = np.array([vector(r, PLAYER_FEATURES) for r in players])
        # Normalize minutes to remaining regulation, preserving mass at zero.
        # Actual future OT minutes can exceed remaining regulation (no truncation).
        self.minute_y = np.array([r['future_minutes']/r['remaining'] for r in players])
        self.minutes.fit(px, self.minute_y)
        self.minute_leaves = self._leaves(self.minutes, px)
        return self

    @staticmethod
    def _draw(forest, groups, y, x, draws=256):
        rng = np.random.default_rng(715)
        leaves = forest.apply(np.asarray(x))
        result = np.empty((len(x), draws)+y.shape[1:])
        for t in range(leaves.shape[1]):
            positions = np.arange(t, draws, leaves.shape[1])
            offsets, lengths, pool = groups[t]
            ids = leaves[:, t]
            # Common fixed uniforms make each marginal forecast independent of
            # batch size/order. Cross-game joint probabilities do not use these
            # sampling uniforms; combo dependence is handled separately.
            uniforms = rng.random(len(positions))
            selections = offsets[ids, None]+(lengths[ids, None]*uniforms[None, :]).astype(np.int32)
            result[:, positions] = y[pool[selections]]
        return result

    def game_draws(self, rows):
        return self._draw(self.game, self.game_leaves, self.game_y,
                          [vector(r, GAME_FEATURES) for r in rows])

    def minute_draws(self, rows):
        draws = self._draw(self.minutes, self.minute_leaves, self.minute_y,
                           [vector(r, PLAYER_FEATURES) for r in rows])
        return np.maximum(0, draws*np.array([r['remaining'] for r in rows])[:, None])

    def prop_probabilities(self, rows, stats, needs):
        minutes = self.minute_draws(rows)
        index = np.array([STATS.index(s) for s in stats])
        rates = np.array([r['rates'][i] for r, i in zip(rows, index)])
        shape = np.maximum(.3, rates*(np.array([r['minutes'] for r in rows])+16))
        mu = minutes*rates[:, None]
        probability = np.divide(shape[:, None], shape[:, None]+mu)
        result = nbinom.sf(np.array(needs)[:, None]-1, shape[:, None], probability).mean(axis=1)
        # Sixth foul/ejection normally eliminates remaining minutes; atypical
        # five-player exceptions require a manual review, never an automatic leg.
        return np.where(np.array([r['fouls'] >= 6 for r in rows]), 0., result)

    def fit_calibration(self, records):
        for family in sorted({r['family'] for r in records}):
            rows = [r for r in records if r['family'] == family]
            self.calibrators[family] = IsotonicRegression(y_min=.005, y_max=.995, out_of_bounds='clip').fit(
                [r['raw_p'] for r in rows], [r['hit'] for r in rows],
                sample_weight=[r.get('weight', 1.) for r in rows])

    def calibrate(self, family, probability):
        if family not in self.calibrators:
            raise ValueError('Missing independent calibration for '+family)
        return self.calibrators[family].predict(np.atleast_1d(probability))


def game_key(row):
    """All game-line/prop series for one date+matchup collapse to one key."""
    ticker = str(row.get('ticker', ''))
    match = re.search(r'-(\d{2}[A-Z]{3}\d{2}[A-Z]{4,8})(?:-|$)', ticker)
    if match:
        return match.group(1)
    if row.get('event_id'):
        return str(row['event_id'])
    raise ValueError('Missing canonical game identity')


def admission(row, now, evidence):
    """Evidence is frozen calibration-policy data, not a caller probability claim."""
    reasons = []
    p, ask = row.get('p_model'), row.get('ask')
    if not isinstance(p, (float, int)) or not math.isfinite(p) or not .92 <= p <= .97:
        reasons.append('calibrated_probability_below_92')
    if not isinstance(ask, (float, int)) or not math.isfinite(ask) or not 0 < ask < 1:
        reasons.append('invalid_ask')
    elif isinstance(p, (float, int)) and (p-ask > .10 or ask > p-.02):
        reasons.append('market_disagreement_or_no_price_edge')
    for field in ('state_ts', 'quote_ts'):
        value = row.get(field)
        if not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= now-value <= 15:
            reasons.append('missing_or_stale_'+field)
    if row.get('state') != 'in' or row.get('period', 5) > 4:
        reasons.append('unsupported_game_state')
    if row.get('family') in ('win', 'total', 'team_total') and not 0 < row.get('remaining', 100) <= 12:
        reasons.append('unsupported_game_time')
    if row.get('family') in STATS:
        if row.get('injury_flag') or row.get('ejected') or row.get('minutes_restriction'):
            reasons.append('known_availability_risk')
        if not row.get('lineup_valid') or row.get('on_floor') is not True:
            reasons.append('missing_or_benched_lineup')
        if row.get('fouls', 6) >= 4 or row.get('prior_games', 0) < 5:
            reasons.append('foul_or_role_uncertainty')
        if abs(row.get('margin', 100)) >= 15 or row.get('team_starters', 0) < 3:
            reasons.append('blowout_or_starter_shutdown')
        if row.get('need', 0) <= 0:
            reasons.append('already_clinched_not_a_new_leg')
        if row.get('starter') is not True or row.get('need', 100) > 2 or row.get('remaining', 0) < 4:
            reasons.append('outside_validated_prop_rule')
    if row.get('family') in ('total', 'team_total') and abs(row.get('margin', 100)) >= 15:
        reasons.append('blowout_total_unverified')
    cell = evidence.get(row.get('family'), {})
    if (cell.get('status') != 'certified' or cell.get('games', 0) < 100
            or cell.get('lower95', 0) < .92 or cell.get('model_version') != VERSION
            or cell.get('rule_id') != RULE_ID):
        reasons.append('not_proven_92_on_independent_games')
    if cell.get('live_quote_validated') is not True:
        reasons.append('no_current_season_synchronized_quote_validation')
    return not reasons, reasons


def combo(rows, min_multiplier=250., maker_fraction=.70, fee_fraction=.07):
    """Enumerate one-per-game paper combos; never pad an infeasible target.

    Independence is labeled, with a Frechet/union-bound lower probability that
    remains valid under unknown dependence, including common model error.
    maker_fraction is a pricing scenario, never a fabricated executable quote.
    """
    from itertools import combinations, product
    if not 0 < maker_fraction <= 1 or fee_fraction < 0 or min_multiplier < 1:
        raise ValueError('Invalid combo policy')
    by_game = defaultdict(list)
    for row in rows:
        if row.get('admitted') is True:
            by_game[game_key(row)].append(row)
    if len(by_game) > 12:
        raise ValueError('Enumeration supports at most twelve games')
    groups = [sorted(v, key=lambda r: -(r['p_model']-r['ask']))[:3] for v in by_game.values()]
    best, best_any = None, None
    for size in range(1, len(groups)+1):
        for subset in combinations(groups, size):
            for legs in product(*subset):
                ask_product = math.prod(r['ask'] for r in legs)
                posted = 1/ask_product
                projected = maker_fraction*posted/(1+fee_fraction)
                independent = math.prod(r['p_model'] for r in legs)
                lower = max(0., 1-sum(1-r['p_model'] for r in legs))
                candidate = dict(legs=list(legs), posted_multiplier=posted,
                                 scenario_net_multiplier=projected, p_independence=independent,
                                 p_dependence_lower=lower, scenario_ev=independent*projected-1,
                                 scenario_ev_dependence_lower=lower*projected-1,
                                 quote_is_scenario=True, order_ready=False, accepted=False)
                if best_any is None or projected > best_any['scenario_net_multiplier']:
                    best_any = candidate
                if (projected >= min_multiplier and candidate['scenario_ev_dependence_lower'] > 0
                        and (best is None or candidate['scenario_ev'] > best['scenario_ev'])):
                    best = candidate
    return dict(status='paper_candidate' if best else 'NO_BET_INFEASIBLE', candidate=best,
                best_attainable=best_any, games=len(groups), minimum_multiplier=min_multiplier,
                reason=None if best else 'Insufficient independently qualified games/price/positive dependence-bound EV for requested multiplier',
                order_ready=False, accepted=False)

"""Earlier-date hierarchical rate x projected exposure, with coherent CDF calibration.

Hyperparameters are fixed in source before evaluating 2025/2026. Training uses
seasons <=2023, calibration 2024, final tests 2025 and 2026. No market prices enter
these independent player models. All probabilities are conditional on playing.
"""
from collections import defaultdict
from itertools import groupby
import math
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import nbinom, poisson
from .data import COUNT, MARKETS

VERSION = 'sport-priors-v1'
# Equivalent games for nested career -> last season -> current-season estimates.
STRENGTH = {'nhl': (12., 10., 6.), 'nfl': (6., 6., 4.), 'cfb': (4., 4., 3.)}
DEFAULT = {'player_shots_on_goal': 1.56, 'player_points': .45, 'player_goals': .18,
           'player_assists': .27, 'player_saves': 25., 'player_rush_yds': 35.,
           'player_reception_yds': 35., 'player_pass_yds': 210., 'player_receptions': 3.,
           'player_anytime_td': .25, 'player_pass_tds': 1.5, 'player_pass_completions': 18.}


def weighted_mean(values, prior, strength):
    return (sum(values) + strength * prior) / (len(values) + strength)


class State:
    def __init__(self, sport):
        self.sport = sport
        self.players = defaultdict(list)
        # Sum y, sum exposure, N; maintained only after completing each date batch.
        self.roles = defaultdict(lambda: np.zeros(3))
        self.defense = defaultdict(lambda: np.zeros(2))
        self.pool = defaultdict(lambda: np.zeros(2))
        self.plays = defaultdict(list)
        self.asof = '1900-01-01'

    def make(self, r, market):
        day, season, pid = r['date'], r['season'], r['pid']
        if self.asof >= day:
            raise ValueError('State must contain strictly earlier dates')
        hist = [x for x in self.players.get(pid, ()) if x['date'] < day and market in x['y']]
        current = [x for x in hist if x['season'] == season][-20:]
        last = [x for x in hist if x['season'] == season - 1]
        career = [x for x in hist if x['season'] < season - 1][-100:]
        role = r['pos']
        sy, se, nrole = self.roles[(role, market)]
        default_exp = 55. if role == 'G' else 14. if self.sport == 'nhl' else 35. if self.sport == 'nfl' else 65.
        role_exp = se / nrole if nrole else default_exp
        role_rate = sy / se if se > 0 else DEFAULT[market] / role_exp
        c_w, l_w, rate_w = STRENGTH[self.sport]

        def prior_rate(records, prior, strength):
            obs = [x for x in records if x.get('exposure') is not None and x['exposure'] > 0]
            return ((sum(x['y'][market] for x in obs) + strength * role_exp * prior) /
                    (sum(x['exposure'] for x in obs) + strength * role_exp))

        career_rate = prior_rate(career, role_rate, c_w)
        last_rate = prior_rate(last, career_rate, l_w)
        rate = prior_rate(current, last_rate, rate_w)
        prior_exp = weighted_mean([x['exposure'] for x in career if x.get('exposure') is not None], role_exp, c_w)
        prior_exp = weighted_mean([x['exposure'] for x in last if x.get('exposure') is not None], prior_exp, l_w)
        exposure = weighted_mean([x['exposure'] for x in current[-5:] if x.get('exposure') is not None], prior_exp, 3.)
        snap_projection = None
        if self.sport == 'nfl':
            snaps_old = [x['snap_share'] for x in hist if x.get('snap_share') is not None and x['season'] < season][-20:]
            snaps_now = [x['snap_share'] for x in current[-5:] if x.get('snap_share') is not None]
            snap_projection = weighted_mean(snaps_now, weighted_mean(snaps_old, min(1., role_exp / 63.), 4.), 3.)
            team_plays = weighted_mean(self.plays.get(r['team'], [])[-8:], 63., 4.)
            exposure = float(np.clip(snap_projection, 0., 1.)) * team_plays
        if self.sport == 'nhl':
            exposure = float(np.clip(exposure, 35. if role == 'G' else 2., 65. if role == 'G' else 32.))
        # Opponent-position per-player totals, heavily shrunk; no same-game inputs.
        dy, dn = self.defense[(r['opp'], role, market)]
        ly, ln = self.pool[(role, market)]
        league = ly / ln if ln else DEFAULT[market]
        opponent = (dy + 100 * league) / (dn + 100)
        factor = float(np.clip(opponent / max(league, .01), .75, 1.25))
        mu = rate * exposure * factor
        # If none of this player's exposure was observed, fall back explicitly.
        observed = sum(x.get('exposure') is not None for x in hist)
        if hist and not observed:
            prior = weighted_mean([x['y'][market] for x in last], DEFAULT[market], l_w)
            mu = weighted_mean([x['y'][market] for x in current], prior, rate_w) * factor
        recent = hist[-10:]
        # Explicit, reproducible historical baseline; not the current v2 model.
        if self.sport == 'nhl' and market != 'player_saves':
            baseline = (sum(x['y'][market] for x in current[-10:]) + 10 * DEFAULT[market]) / (len(current[-10:]) + 10)
        else:
            baseline = weighted_mean([x['y'][market] for x in recent], DEFAULT[market], 3.)
        return dict(mean=max(.001, mu) if market in COUNT else mu, baseline_mean=baseline,
                    pid=pid, name=r['name'], team=r['team'], opp=r['opp'], pos=role,
                    date=day, season=season, gid=r['gid'], market=market, features_asof=self.asof,
                    n_current=len([x for x in hist if x['season'] == season]), n_last=len(last), n_career=len(hist),
                    last_season_rate=last_rate, career_rate=career_rate, archetype_rate=role_rate,
                    projected_exposure=exposure, projected_snap_share=snap_projection, exposure_observations=observed,
                    exposure_proxy=self.sport == 'cfb', opponent_factor=factor,
                    cold_start=not hist, y=r.get('y', {}).get(market))

    def update_batch(self, rows):
        if not rows:
            return
        days = {r['date'] for r in rows}
        if len(days) != 1 or next(iter(days)) <= self.asof:
            raise ValueError('Update exactly one new date at a time')
        seen_team = set()
        for r in rows:
            self.players[r['pid']].append(r)
            for market, value in r['y'].items():
                role = r['pos']
                exp = r.get('exposure')
                if exp is not None and exp > 0:
                    self.roles[(role, market)] += [value, exp, 1]
                self.defense[(r['opp'], role, market)] += [value, 1]
                self.pool[(role, market)] += [value, 1]
            key = (r['gid'], r['team'])
            if key not in seen_team and r.get('team_plays') is not None:
                self.plays[r['team']].append(r['team_plays'])
                seen_team.add(key)
        self.asof = next(iter(days))


def build(rows, sport, until=None):
    state, out = State(sport), []
    for day, batch in groupby(rows, key=lambda r: r['date']):
        if until and day >= until:
            break
        batch = list(batch)
        for r in batch:
            for market in r['y']:
                if market in MARKETS[sport]:
                    out.append(state.make(r, market))
        state.update_batch(batch)
    return out, state


def fit_cdf(p, y):
    p, y = np.asarray(p), np.asarray(y)
    if len(p) < 100 or len(np.unique(y)) < 2:
        return [1., 0.]
    z = logit(np.clip(p, 1e-6, 1-1e-6))
    def objective(v):
        a = v[0] * z + v[1]
        return float(np.mean(np.logaddexp(0., a) - y*a) + .001 * ((v[0]-1)**2 + v[1]**2))
    result = minimize(objective, [1., 0.], bounds=[(.05, 3.), (-3., 3.)], method='L-BFGS-B')
    if not result.success:
        raise RuntimeError('CDF calibration optimization failed: ' + str(result.message))
    return result.x.tolist()


def transform(p, coef):
    p = np.asarray(p, dtype=float)
    q = expit(coef[0] * logit(np.clip(p, 1e-12, 1-1e-12)) + coef[1])
    return np.where(p <= 0, 0., np.where(p >= 1, 1., q))


def raw_sf(mean, line, artifact):
    mu, line = np.broadcast_arrays(np.asarray(mean, float), np.asarray(line, float))
    if artifact['count']:
        alpha = artifact['alpha']
        return (nbinom.sf(np.floor(line), 1/alpha, (1/alpha)/(1/alpha + mu)) if alpha > 1e-6
                else poisson.sf(np.floor(line), mu))
    # A signed empirical residual distribution retains negative rushing yards.
    q = np.asarray(artifact['residuals'])
    z = (line - mu) / np.sqrt(np.abs(mu) + 25.)
    # Midpoint empirical interpolation is continuous and has nonzero tails.
    return 1. - np.interp(z, q, (np.arange(len(q))+.5)/len(q), left=0., right=1.)


def masses(mean, line, artifact, calibrated=True):
    """P(>line), P(<line), P(=line), with count/integer-yard settlement."""
    integer = np.equal(np.asarray(line), np.floor(line))
    # Football yards and counts are integer outcomes. Half-yard continuity bounds
    # give integer pushes real mass under the smoothed residual distribution.
    if artifact['count']:
        over = raw_sf(mean, line, artifact)
        at_least = raw_sf(mean, np.ceil(line)-1, artifact)
    else:
        over = raw_sf(mean, np.floor(line)+.5, artifact)
        at_least = raw_sf(mean, np.ceil(line)-.5, artifact)
    if calibrated:
        over = transform(over, artifact['calibration'])
        at_least = transform(at_least, artifact['calibration'])
    under = 1. - at_least
    push = np.where(integer, np.maximum(0., at_least-over), 0.)
    return over, under, push


def fit(train, calibration, market):
    if len(train) < 100 or not calibration:
        return None
    y = np.asarray([r['y'] for r in train])
    mu = np.asarray([r['mean'] for r in train])
    count = market in COUNT
    alpha = float(np.clip(np.sum((y-mu)**2-y)/max(np.sum(mu**2), 1.), .001, 3.)) if count else None
    residual = np.quantile((y-mu)/np.sqrt(np.abs(mu)+25.), np.linspace(0., 1., 501)).tolist() if not count else None
    art = dict(version=VERSION, market=market, count=count, alpha=alpha, residuals=residual,
               training_cutoff=max(r['date'] for r in train), calibration_cutoff=max(r['date'] for r in calibration),
               n_train=len(train), n_calibration=len(calibration), calibration=[1., 0.])
    # Each player-game has equal weight across its market's fixed lines.
    pp, yy = [], []
    lines = MARKETS[calibration[0]['sport']][market]
    for line in lines:
        cm = np.array([r['mean'] for r in calibration])
        pp.extend(raw_sf(cm, line, art).tolist())
        yy.extend(int(r['y'] > line) for r in calibration)
    art['calibration'] = fit_cdf(pp, yy)
    return art

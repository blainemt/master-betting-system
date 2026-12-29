"""Offline NBA score model scaffold. No feeds, cohort access, or order capability.

Inputs are caller-supplied, previously completed games. This module is an
unvalidated research tool, not a calibrated model or an executable-price test.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Iterable

import numpy as np

CUTOFF = datetime(2026, 8, 1, tzinfo=timezone.utc)


def timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError('timestamp must be an ISO string')
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('invalid timestamp') from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError('timestamp must have a timezone')
    return result.astimezone(timezone.utc)


def finite_number(value, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('invalid numeric input')
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError('numeric input out of bounds')
    return float(value)


def identity(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError('invalid identity')
    return value


def _features(offense, defense, home, rest, teams):
    # Intercept, one effect per offense and defense, home offense, rest contrast.
    n = len(teams)
    row = np.zeros(3 + 2 * n)
    row[0] = 1
    row[1 + teams[offense]] = 1
    row[1 + n + teams[defense]] = 1
    row[1 + 2*n] = home
    row[2 + 2*n] = rest
    return row


@dataclass(frozen=True)
class Fit:
    team_index: dict[str, int]
    beta: np.ndarray
    residual_cov: np.ndarray
    training_games: int
    last_available: str
    asof: str


def fit(games: Iterable[dict], asof: str, *, half_life_days: float = 180,
        ridge: float = 20) -> Fit:
    """Fit recency-weighted ridge to complete caller-supplied training games.

    start < 2026-08-01 and availability < min(asof, 2026-08-01) are
    mandatory. Late/unavailable games are rejected rather than silently used.
    Availability must represent actual publication after the completed game;
    callers must independently authenticate source data and rest features.
    """
    asof_dt = timestamp(asof)
    if asof_dt > CUTOFF:
        raise ValueError('training asof beyond protected cutoff')
    h = finite_number(half_life_days, 1, 3650)
    lam = finite_number(ridge, 0.001, 1e7)
    checked = []
    ids = set()
    for g in games:
        gid = identity(g.get('game_id'))
        if gid in ids:
            raise ValueError('duplicate game')
        ids.add(gid)
        home, away = identity(g.get('home_team')), identity(g.get('away_team'))
        if home == away:
            raise ValueError('same team on both sides')
        start, available = timestamp(g.get('start')), timestamp(g.get('available_at'))
        if not start < available < asof_dt or available >= CUTOFF:
            raise ValueError('unavailable, current-season, or future training game')
        hs = finite_number(g.get('home_score'), 0, 250)
        aw = finite_number(g.get('away_score'), 0, 250)
        if hs != int(hs) or aw != int(aw) or hs == aw:
            raise ValueError('full-game final scores must be unequal integers')
        rest = finite_number(g.get('home_rest_minus_away'), -7, 7)
        checked.append((gid,home,away,start,available,hs,aw,rest))
    if len(checked) < 3:
        raise ValueError('need at least three prior games')
    checked.sort(key=lambda g: g[0])
    teams = {name:i for i,name in enumerate(sorted({g[1] for g in checked}|{g[2] for g in checked}))}
    x, y, weights = [], [], []
    for _,home,away,_,available,hs,aw,rest in checked:
        weight = 2 ** (-(asof_dt - available).total_seconds()/86400/h)
        x.extend((_features(home,away,1,rest,teams), _features(away,home,0,-rest,teams)))
        y.extend((hs,aw)); weights.extend((weight,weight))
    x, y, w = np.asarray(x), np.asarray(y), np.asarray(weights)
    penalty = np.eye(x.shape[1]) * lam
    penalty[0,0] = 0
    beta = np.linalg.solve(x.T @ (w[:,None]*x) + penalty, x.T @ (w*y))
    residual = (y - x @ beta).reshape(-1, 2)
    # Fitted residual covariance is in-sample; it is not calibrated uncertainty.
    game_w = w[::2]
    cov = (residual.T * game_w) @ residual / game_w.sum()
    cov = (cov + cov.T) / 2
    if not np.isfinite(cov).all():
        raise ValueError('invalid residual covariance')
    return Fit(teams,beta,cov,len(checked),max(g[4] for g in checked).isoformat(),asof_dt.isoformat())


def simulate(model: Fit, home_team: str, away_team: str, rest_difference: float,
             *, draws: int = 20000, seed: int = 145):
    """Return one coherent continuous bivariate score sample for a future game.

    Strict binary thresholds only: no integer-score push/void rules, overtime
    mapping, feed authentication, or actual probability calibration is implied.
    """
    if home_team == away_team or home_team not in model.team_index or away_team not in model.team_index:
        raise ValueError('unknown or identical teams')
    rest = finite_number(rest_difference,-7,7)
    if isinstance(draws,bool) or not isinstance(draws,int) or not 10000 <= draws <= 100000:
        raise ValueError('draws must be an integer from 10000 to 100000')
    if isinstance(seed,bool) or not isinstance(seed,int):
        raise ValueError('invalid seed')
    means = np.array([_features(home_team,away_team,1,rest,model.team_index) @ model.beta,
                      _features(away_team,home_team,0,-rest,model.team_index) @ model.beta])
    if not np.isfinite(means).all():
        raise ValueError('invalid model means')
    # Deterministic seed is for reproducibility, not a claim of statistical validity.
    draws_ = np.random.default_rng(seed).multivariate_normal(means,model.residual_cov,size=draws,check_valid='raise')
    return draws_


def ladder(sample, kind: str, strikes: Iterable[float]):
    """Strict > threshold is YES, its exact complement is NO."""
    sample = np.asarray(sample)
    if sample.ndim != 2 or sample.shape[1] != 2 or len(sample) == 0 or not np.isfinite(sample).all():
        raise ValueError('invalid paired scores')
    if kind == 'home_margin': values = sample[:,0] - sample[:,1]
    elif kind == 'total': values = sample[:,0] + sample[:,1]
    elif kind == 'home_total': values = sample[:,0]
    elif kind == 'away_total': values = sample[:,1]
    else: raise ValueError('unsupported contract kind')
    out=[]
    for strike in strikes:
        k = finite_number(strike,-500,500)
        p = float(np.mean(values > k))
        out.append({'kind':kind,'strike':k,'yes':p,'no':1-p})
    return out

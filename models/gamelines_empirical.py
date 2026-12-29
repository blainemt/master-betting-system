"""Paper-only, coherent game-score law learned from earlier OOF errors.

This is an exact weighted finite mixture, not Monte Carlo evidence. It does not
read prices, make tickets, or confer certification. Signed spreads are handicaps
of the selected team. A tied final is removed before any market is evaluated.
"""
from datetime import date
import math

import numpy as np

VERSION = 'gamelines-paired-residual-paper-v1'
CONTEXT_PRIOR = 200


def _covariance(value):
    cov = np.asarray(value, dtype=float)
    if (cov.shape != (2, 2) or not np.isfinite(cov).all()
            or not np.allclose(cov, cov.T) or np.linalg.eigvalsh(cov).min() <= 0):
        raise ValueError('A finite positive definite paired covariance is required')
    return cov


def fit(rows, sport, target_season):
    """Freeze two earlier seasons; each eligible game supplies ONE residual pair."""
    if sport not in ('nba', 'nhl', 'cbb'):
        raise ValueError('Unsupported sport')
    selected = [r for r in rows if r['eligible_oos']
                and target_season - 2 <= int(r['season']) < target_season]
    selected.sort(key=lambda r: (r['date'], r['gid']))
    if len({r['gid'] for r in selected}) != len(selected):
        raise ValueError('Repeated training game')
    if len(selected) < 100:
        return None
    errors, early, gids = [], [], []
    for r in selected:
        if (r.get('sport', sport) != sport or r['features_asof'] >= r['date']
                or not r['mean_fit_cutoff'] or r['mean_fit_cutoff'] >= r['date']
                or not r['variance_cutoff'] or r['variance_cutoff'] >= r['date']):
            raise ValueError('Residual source must be a strictly chronological OOF forecast')
        cov = _covariance([[r['cov_hh'], r['cov_ha']], [r['cov_ha'], r['cov_aa']]])
        residual = np.array([r['home_score'] - r['home_mean'], r['away_score'] - r['away_mean']])
        if not np.isfinite(residual).all():
            raise ValueError('Invalid training score or mean')
        errors.append(np.linalg.solve(np.linalg.cholesky(cov), residual).tolist())
        early.append(bool(r['early']))
        gids.append(str(r['gid']))
    return dict(version=VERSION, sport=sport, target_season=int(target_season),
                cutoff=max(r['date'] for r in selected), n=len(selected),
                standardized_pairs=errors, early=early, training_gids=gids,
                context_prior=CONTEXT_PRIOR, eligible=False)


class ScoreLaw:
    """All game markets are projections of these same weighted integer scores."""

    def __init__(self, mu, cov, *, sport, day, season, early, artifact):
        date.fromisoformat(day)
        if (not artifact or artifact.get('version') != VERSION or artifact.get('sport') != sport
                or artifact.get('target_season') != season or artifact.get('cutoff', day) >= day
                or artifact.get('context_prior') != CONTEXT_PRIOR):
            raise ValueError('Missing, mismatched or nonhistorical residual artifact')
        mu = np.asarray(mu, dtype=float)
        cov = _covariance(cov)
        if mu.shape != (2,) or not np.isfinite(mu).all() or (mu < 0).any():
            raise ValueError('Finite nonnegative paired means required')
        z = np.asarray(artifact['standardized_pairs'], dtype=float)
        flags = np.asarray(artifact['early'], dtype=bool)
        if (z.shape != (artifact['n'], 2) or len(flags) != len(z) or len(z) < 100
                or not np.isfinite(z).all()):
            raise ValueError('Invalid empirical residual pool')
        local = flags == bool(early)
        # Inherited context shrinkage: 200 global pseudo-games plus local games.
        weights = np.full(len(z), CONTEXT_PRIOR / (local.sum() + CONTEXT_PRIOR) / len(z))
        weights[local] += 1 / (local.sum() + CONTEXT_PRIOR)
        scores = np.maximum(0, np.rint(mu + z @ np.linalg.cholesky(cov).T))
        keep = scores[:, 0] != scores[:, 1]
        if not keep.any():
            raise ValueError('No decisive score mass')
        self.scores = scores[keep]
        self.weights = weights[keep] / weights[keep].sum()
        self.cutoff = artifact['cutoff']
        self.training_games = len(z)
        self.accepted_pairs = int(keep.sum())

    def probability(self, market, selection, line=0., team=None):
        if isinstance(line, bool) or not math.isfinite(float(line)):
            raise ValueError('Finite line required')
        h, a = self.scores.T
        if market in ('ML', 'SPREAD') and selection in ('home', 'away'):
            v = (h - a if selection == 'home' else a - h) + (line if market == 'SPREAD' else 0.)
        elif market in ('TOTAL', 'TEAM_TOTAL') and selection in ('over', 'under'):
            if market == 'TEAM_TOTAL' and team not in ('home', 'away'):
                raise ValueError('Team total requires home/away team')
            v = (h + a if market == 'TOTAL' else h if team == 'home' else a) - line
            if selection == 'under':
                v = -v
        else:
            raise ValueError('Unsupported market/selection')
        win, loss, push = (float(self.weights[test].sum()) for test in (v > 0, v < 0, v == 0))
        conditional = win / (win + loss) if win + loss else None
        return dict(prob=conditional, win=win, loss=loss, push=push, eligible=False,
                    version=VERSION, cutoff=self.cutoff, training_games=self.training_games,
                    accepted_pairs=self.accepted_pairs,
                    integration='exact finite mixture; no Monte Carlo standard error',
                    reason='paper_only_no_offered_strike_or_prospective_certification')

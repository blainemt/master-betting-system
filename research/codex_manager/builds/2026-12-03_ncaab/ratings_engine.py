"""Our score model: opponent-adjusted offense/defense/tempo, no odds features.

Daily ridge fits use only earlier game DAYS (extra conservative about finishes).
Preseason ratings regress toward the league according to returning-minute share.
Historical continuity uses players seen in earlier games, never future minutes or
end-of-season rosters. A current roster can be used only after its receipt time.
"""
from dataclasses import dataclass
import json

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import lsqr
from scipy.stats import norm

from pathlib import Path
DATA = Path(__file__).resolve().parent / 'no_roster_input'
def save_json(*args, **kwargs):
    raise RuntimeError('Writes are disabled in the frozen engine')

CONFIG = dict(version='cbb_efficiency_v1', league_efficiency=105.0, league_tempo=68.0,
              home_points=3.2, prior_games=8.0, tempo_prior_weight=2.0,
              retention_floor=.40, retention_continuity=.40, unknown_continuity=.40,
              tempo_retention=.65, new_non_d1_off=-12.0, new_non_d1_def=-12.0)


def scalar(x):
    return float(np.asarray(x))


def gt_probability(mean, sd, line, no_ties=False):
    """P(integer outcome > line), continuity corrected; final margin excludes 0."""
    boundary = np.floor(line) + .5
    p = norm.sf((boundary - mean) / sd)
    if no_ties:
        zero = norm.cdf((.5 - mean) / sd) - norm.cdf((-.5 - mean) / sd)
        p = (p - zero * (boundary < 0)) / (1 - zero)
    return np.clip(p, 1e-6, 1 - 1e-6)


def eq_probability(mean, sd, value, no_ties=False):
    p = norm.cdf((value + .5 - mean) / sd) - norm.cdf((value - .5 - mean) / sd)
    if no_ties:
        zero = norm.cdf((.5 - mean) / sd) - norm.cdf((-.5 - mean) / sd)
        p = np.where(np.asarray(value) == 0, 0, p / (1 - zero))
    return np.clip(p, 0, 1)


@dataclass
class Ratings:
    team_ids: list
    offense: np.ndarray
    defense: np.ndarray
    tempo: np.ndarray
    counts: np.ndarray
    prior_counts: np.ndarray
    continuity: np.ndarray
    continuity_source: list


class RatingEngine:
    def __init__(self, games, participation, config=None):
        self.config = config or CONFIG
        self.games = games
        self.participation = participation
        self.ids = sorted(set(games.home_id) | set(games.away_id))
        self.index = {int(t): i for i, t in enumerate(self.ids)}
        self.n = len(self.ids)
        self.previous = None
        self.roster_continuity = {}
        self.roster_at = None
        snapshot_file = DATA / 'roster_continuity_snapshots.json'
        self.roster_snapshots = json.loads(snapshot_file.read_text()) if snapshot_file.exists() else []
        receipts = sorted((DATA / 'raw/rosters_2027').glob('*.receipt.json'))
        if receipts and (DATA / 'roster_continuity_2027.csv').exists():
            self.roster_at = pd.Timestamp(json.loads(receipts[0].read_text())['fetched_at'])
            rc = pd.read_csv(DATA / 'roster_continuity_2027.csv')
            self.roster_continuity = dict(zip(rc.team_id.astype(int), rc.returning_minutes_share))

    def fit(self, season, day, before):
        cfg, n = self.config, self.n
        if 'game_day' in before and (before.game_day >= day).any():
            raise ValueError('Ratings may use only strictly earlier game days')
        if 'season' in before and (before.season != season).any():
            raise ValueError('Current-season fit received another season')
        season_rows = self.games[self.games.season == season]
        d1 = set(season_rows.loc[season_rows.home_conference.notna(), 'home_id']) | set(season_rows.loc[season_rows.away_conference.notna(), 'away_id'])
        baseline = np.array([0. if t in d1 else cfg['new_non_d1_off'] for t in self.ids])
        continuity = np.full(n, cfg['unknown_continuity'])
        sources = ['unknown_league_prior'] * n
        prev_counts = np.zeros(n)
        if self.previous is None:
            prior_o = baseline.copy()
            prior_d = baseline.copy()
            prior_t = np.zeros(n)
        else:
            # Lower-bound continuity from strictly prior participation only.
            prev_players = self.participation[self.participation.season == season - 1]
            current_players = self.participation[self.participation.game_id.isin(before.game_id)]
            seen = set(map(tuple, current_players[['team_id', 'athlete_id']].values))
            minutes = prev_players.groupby(['team_id', 'athlete_id']).minutes.sum()
            seen_teams = set(current_players.team_id)
            for team, mins in minutes.groupby(level=0):
                i = self.index.get(int(team))
                if i is not None and team in seen_teams:
                    continuity[i] = sum(v for key, v in mins.items() if key in seen) / mins.sum()
                    sources[i] = 'earlier_games_returning_minutes'
            # This branch cannot run for past seasons or before the roster was fetched.
            cutoff = pd.Timestamp(day, tz='America/New_York').tz_convert('UTC')
            roster_at, roster_continuity = self.roster_at, self.roster_continuity
            if self.roster_snapshots:
                available = [s for s in self.roster_snapshots if pd.Timestamp(s['fetched_at']) <= cutoff]
                roster_at, roster_continuity = None, {}
                if available:
                    snapshot = max(available, key=lambda s: s['fetched_at'])
                    roster_at = pd.Timestamp(snapshot['fetched_at'])
                    roster_continuity = {int(k): v for k, v in snapshot['teams'].items()}
            if season == 2027 and roster_at is not None and roster_at <= cutoff:
                for team, fraction in roster_continuity.items():
                    if team in self.index:
                        i = self.index[team]
                        continuity[i], sources[i] = fraction, 'current_roster_snapshot'
            retention = cfg['retention_floor'] + cfg['retention_continuity'] * continuity
            prev_counts = self.previous.counts.copy()
            known = prev_counts >= 8
            prior_o = np.where(known, self.previous.offense * retention, baseline)
            prior_d = np.where(known, self.previous.defense * retention, baseline)
            prior_t = np.where(known, self.previous.tempo * cfg['tempo_retention'], 0.)
        valid = before[before.box_valid & before.final].copy()
        counts = np.zeros(n)
        if len(valid) == 0:
            return Ratings(self.ids, prior_o, prior_d, prior_t, counts, prev_counts, continuity, sources)
        h = valid.home_id.map(self.index).to_numpy(int)
        a = valid.away_id.map(self.index).to_numpy(int)
        for i in np.concatenate([h, a]):
            counts[i] += 1
        m = len(valid)
        rows = np.repeat(np.arange(2 * m), 2)
        cols = np.column_stack([np.r_[h, a], n + np.r_[a, h]]).ravel()
        values = np.tile([1., -1.], 2 * m)
        design = sparse.csr_matrix((values, (rows, cols)), shape=(2 * m, 2 * n))
        hc = cfg['home_points'] * (~valid.neutral).to_numpy() * 50 / valid.possessions.to_numpy()
        y = np.r_[valid.home_score.to_numpy() / valid.possessions.to_numpy() * 100 - hc,
                  valid.away_score.to_numpy() / valid.possessions.to_numpy() * 100 + hc] - cfg['league_efficiency']
        weight = np.sqrt(cfg['prior_games'])
        prior = np.r_[prior_o, prior_d]
        augmented = sparse.vstack([design, sparse.eye(2 * n) * weight], format='csr')
        solution = lsqr(augmented, np.r_[y, weight * prior], atol=1e-7, btol=1e-7, iter_lim=150)[0]
        tdesign = sparse.csr_matrix((np.full(2 * m, .5), (np.repeat(np.arange(m), 2), np.column_stack([h, a]).ravel())), shape=(m, n))
        tw = np.sqrt(cfg['tempo_prior_weight'])
        tempo = lsqr(sparse.vstack([tdesign, sparse.eye(n) * tw], format='csr'),
                     np.r_[valid.tempo.to_numpy() - cfg['league_tempo'], tw * prior_t],
                     atol=1e-7, btol=1e-7, iter_lim=100)[0]
        return Ratings(self.ids, solution[:n], solution[n:], tempo, counts, prev_counts, continuity, sources)

    def predict(self, rating, game):
        h, a = self.index[int(game.home_id)], self.index[int(game.away_id)]
        c = self.config
        pace = np.clip(c['league_tempo'] + .5 * (rating.tempo[h] + rating.tempo[a]), 50, 85)
        hca = c['home_points'] * (not game.neutral)
        margin = pace / 100 * (rating.offense[h] + rating.defense[h] - rating.offense[a] - rating.defense[a]) + hca
        total = pace / 100 * (2 * c['league_efficiency'] + rating.offense[h] + rating.offense[a] - rating.defense[h] - rating.defense[a])
        return dict(raw_margin=float(margin), raw_total=float(total), predicted_tempo=float(pace),
                    min_games=int(min(rating.counts[h], rating.counts[a])),
                    home_games=int(rating.counts[h]), away_games=int(rating.counts[a]),
                    home_prior_games=int(rating.prior_counts[h]), away_prior_games=int(rating.prior_counts[a]),
                    home_continuity=float(rating.continuity[h]), away_continuity=float(rating.continuity[a]),
                    home_continuity_source=rating.continuity_source[h], away_continuity_source=rating.continuity_source[a])


TARGETS = dict(margin=('margin', 'raw_margin'), total=('total_points', 'raw_total'),
               h1_margin=('h1_margin', 'raw_margin'), h1_total=('h1_total', 'raw_total'))


def fit_calibrator(train):
    """Affine means and early-season residual SD, trained on PRIOR seasons only."""
    output = dict(training_seasons=sorted(map(int, train.season.unique())), n_games=len(train), targets={})
    for name, (target, feature) in TARGETS.items():
        f = train.dropna(subset=[target, feature])
        if len(f) < 200:
            raise ValueError('At least 200 previous predictions required for calibration')
        x = np.column_stack([np.ones(len(f)), f[feature].to_numpy()])
        beta = np.linalg.lstsq(x, f[target].to_numpy(), rcond=None)[0]
        residual = f[target].to_numpy() - x @ beta
        groups = {}
        for label, mask in [('early', f.min_games.to_numpy() < 5), ('regular', f.min_games.to_numpy() >= 5)]:
            local = residual[mask]
            # Small early samples shrink toward the full training residual variance.
            variance = (np.sum(local ** 2) + 100 * np.mean(residual ** 2)) / (len(local) + 100)
            groups[label] = dict(sd=float(np.sqrt(variance)), n=int(len(local)))
        output['targets'][name] = dict(intercept=float(beta[0]), slope=float(beta[1]), residual_groups=groups,
                                       train_n=len(f))
    return output


def apply_calibrator(frame, cal):
    f = frame.copy()
    for name, (_, feature) in TARGETS.items():
        t = cal['targets'][name]
        f[f'mean_{name}'] = t['intercept'] + t['slope'] * f[feature]
        f[f'sd_{name}'] = np.where(f.min_games < 5, t['residual_groups']['early']['sd'], t['residual_groups']['regular']['sd'])
    f['p_home_win'] = gt_probability(f.mean_margin, f.sd_margin, 0, no_ties=True)
    f['p_home_h1_win'] = gt_probability(f.mean_h1_margin, f.sd_h1_margin, 0)
    f['p_away_h1_win'] = gt_probability(-f.mean_h1_margin, f.sd_h1_margin, 0)
    f['p_h1_tie'] = eq_probability(f.mean_h1_margin, f.sd_h1_margin, 0)
    return f


def build_features(asof='2026-11-05', quiet=False):
    games = pd.read_parquet(DATA / 'games.parquet')
    players = pd.read_parquet(DATA / 'participation.parquet')
    engine = RatingEngine(games, players)
    features, rating_rows = [], []
    for season in sorted(games.season.unique()):
        sg = games[(games.season == season) & (games.game_day <= asof)]
        last = None
        for day, today in sg.groupby('game_day', sort=True):
            before = sg[(sg.game_day < day) & sg.final]
            rating = engine.fit(int(season), day, before)
            for game in today.itertuples(index=False):
                features.append(dict(game_id=game.game_id, **engine.predict(rating, game)))
            last = day
        if last is not None:
            end_day = (pd.Timestamp(asof) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
            end_rating = engine.fit(int(season), end_day, sg[sg.final])
            engine.previous = end_rating
            for i, team in enumerate(engine.ids):
                if end_rating.counts[i] or end_rating.prior_counts[i]:
                    rating_rows.append(dict(season=int(season), team_id=team,
                        adjusted_offense=CONFIG['league_efficiency'] + float(end_rating.offense[i]),
                        adjusted_defense=CONFIG['league_efficiency'] - float(end_rating.defense[i]),
                        adjusted_tempo=CONFIG['league_tempo'] + float(end_rating.tempo[i]),
                        games=int(end_rating.counts[i]), prior_games=int(end_rating.prior_counts[i]),
                        continuity=float(end_rating.continuity[i]), continuity_source=end_rating.continuity_source[i]))
        if not quiet:
            print('features', season, len(sg), flush=True)
    result = games.merge(pd.DataFrame(features), on='game_id', how='inner', validate='one_to_one')
    result['margin'] = result.home_score - result.away_score
    result['total_points'] = result.home_score + result.away_score
    result['h1_margin'] = result.home_h1 - result.away_h1
    result['h1_total'] = result.home_h1 + result.away_h1
    result.to_parquet(DATA / 'features.parquet', index=False)
    pd.DataFrame(rating_rows).to_csv(DATA / 'ratings.csv', index=False)
    save_json(DATA / 'model_config.json', CONFIG)
    return result


if __name__ == '__main__':
    import argparse
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through', default=(datetime.now(ZoneInfo('America/New_York')).date()+timedelta(days=1)).isoformat())
    args = parser.parse_args()
    build_features(asof=args.through)

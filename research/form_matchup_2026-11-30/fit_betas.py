"""Fit and freeze the registered one-at-a-time coefficients on train only.

The likelihood is Gaussian, with a fixed residual scale estimated separately
for each raw-stat target from the pre-cutoff baseline residuals. Cluster
bootstrap draws are at game level; no holdout source is opened here.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CUTOFF = '2026-10-01'
WINDOWS = (3, 5, 10, 20)
PROP = [f'F-{kind}-{w}' for kind in ('EQ', 'MW') for w in WINDOWS] + ['M-DVP', 'M-PACE', 'M-RATE', 'X-PRIM']
TEAM = [f'TF-{kind}-{w}' for kind in ('EQ', 'MW') for w in WINDOWS] + ['TM-DEF', 'TM-PACE', 'TX-PRIM']


def paired_teams(frame):
    home = frame[frame.home == True].copy()  # noqa: E712
    away = frame[frame.home == False].copy()  # noqa: E712
    both = home.merge(away, on=['sport', 'gid', 'date'], suffixes=('_h', '_a'), validate='one_to_one')
    rows = []
    for target in ('spread', 'total'):
        sign = -1 if target == 'spread' else 1
        item = pd.DataFrame({'sport': both.sport, 'gid': both.gid, 'date': both.date,
                             'home_team': both.team_h, 'away_team': both.team_a,
                             'market': target, 'actual': both.score_h + sign * both.score_a,
                             'baseline_mean': both.baseline_score_h + sign * both.baseline_score_a})
        for key in TEAM:
            column = key if key in ('TM-DEF', 'TM-PACE') else f'{key}-{target}'
            item[key] = (both[f'{column}_h'] + sign * both[f'{column}_a']) / 2
        rows.append(item)
    return pd.concat(rows, ignore_index=True)


def estimate(frame, keys, seed):
    assert (frame.date.astype(str) < CUTOFF).all()
    frame = frame.copy()
    frame['residual'] = frame.actual - frame.baseline_mean
    scales = frame.groupby('market').residual.std(ddof=0).to_dict()
    assert all(np.isfinite(v) and v > 0 for v in scales.values())
    frame['variance'] = frame.market.map(scales) ** 2
    output = {}
    for key in keys:
        part = frame.dropna(subset=[key, 'actual', 'baseline_mean', 'variance']).copy()
        z = part[key].to_numpy(dtype=float)
        r = part.residual.to_numpy(dtype=float)
        v = part.variance.to_numpy(dtype=float)
        good = np.isfinite(z) & np.isfinite(r) & np.isfinite(v) & (v > 0)
        part = part.loc[good].copy()
        z, r, v = z[good], r[good], v[good]
        assert len(part) and np.dot(z / v, z) > 0
        beta = float(np.sum(z * r / v) / np.sum(z * z / v))
        # Centered slope in outcome units, descriptive, with an intercept.
        part['z'] = z
        part['r'] = r
        part['zz'] = z * z
        part['zr'] = z * r
        clusters = part.groupby('gid', sort=True)[['z', 'r', 'zz', 'zr']].sum()
        clusters['n'] = part.groupby('gid', sort=True).size()
        sums = clusters.to_numpy(dtype=float)
        def slope(a):
            sz, sr, szz, szr, n = np.moveaxis(a, -1, 0)
            return (szr - sz * sr / n) / (szz - sz * sz / n)
        point = float(slope(sums.sum(axis=0)))
        rng = np.random.default_rng(seed)
        samples = rng.integers(0, len(sums), size=(2000, len(sums)))
        interval = np.quantile(slope(sums[samples].sum(axis=1)), [0.05, 0.95])
        delta = (r*r - (r - beta*z)**2) / (2*v)
        output[key] = {'beta': beta, 'n_rows': int(len(part)), 'n_games': int(part.gid.nunique()),
                       'n_days': int(part.date.nunique()), 'delta_ll_per_row': float(delta.mean()),
                       'slope': point, 'slope_ci90': interval.tolist()}
    return {'likelihood': 'Gaussian; variance frozen by target from baseline residuals',
            'residual_sd_by_market': scales, 'coefficients': output}


def main():
    path = HERE / 'betas.json'
    if path.exists() and json.loads(path.read_text()).get('holdout_scoring_authorized'):
        raise RuntimeError('Coefficients are frozen; do not refit after the holdout is opened.')
    skaters = pd.read_parquet(HERE / 'skater_train_panel.parquet')
    nfl = pd.read_parquet(HERE / 'nfl_train_panel.parquet').rename(columns={'game_id': 'gid'})
    teams = paired_teams(pd.read_parquet(HERE / 'team_train_panel.parquet'))
    pools = {'P1': (skaters[skaters.sport == 'nba'], PROP),
             'P2': (skaters[skaters.sport == 'nhl'], PROP), 'P3': (nfl, PROP),
             'P4': (teams[teams.sport == 'nba'], TEAM),
             'P5': (teams[teams.sport == 'nhl'], TEAM),
             'P6': (teams[teams.sport == 'nfl'], TEAM)}
    frozen = {'state': 'frozen', 'train_cutoff_exclusive': CUTOFF,
              'method': 'One Gaussian likelihood coefficient per pool, no market; ordinary maximum likelihood with game-clustered bootstrap slope intervals. A raw-stat beta is applied as the registered logit adjustment for probability scoring.',
              'bootstrap_replicates': 2000, 'bootstrap_seed': 20261130,
              'team_pairing': 'home minus away for spread, home plus away for total; features are corresponding half-difference or half-sum',
              'pools': {}, 'holdout_scoring_authorized': False}
    for i, (pool, (frame, keys)) in enumerate(pools.items()):
        frozen['pools'][pool] = estimate(frame, keys, 20261130 + i)
    assert sum(len(x['coefficients']) for x in frozen['pools'].values()) == 69
    frozen['holdout_scoring_authorized'] = True
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(frozen, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)
    print('Frozen 69 coefficients from train only:', path)


if __name__ == '__main__':
    main()

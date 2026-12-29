"""Fixed historical joint study, no databases or network."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd
from scipy.special import ndtri, roots_legendre
from scipy.stats import gamma, nbinom

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def prepare(d):
    rec = pd.to_numeric(d.receptions, errors='coerce')
    yards = pd.to_numeric(d.receiving_yards, errors='coerce')
    season = pd.to_numeric(d.season, errors='coerce')
    week = pd.to_numeric(d.week, errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.isin(['WR', 'TE', 'RB']) &
          d.player_id.notna() & d.game_id.notna() & np.isfinite(rec) &
          (rec >= 0) & (rec == np.floor(rec)) & np.isfinite(yards) &
          np.isfinite(season) & np.isfinite(week))
    x = d.loc[ok, ['player_id', 'game_id', 'season', 'week', 'receptions', 'receiving_yards']].copy()
    x['season'] = season[ok].astype(int)
    x['week'] = week[ok].astype(int)
    x['receptions'] = rec[ok].astype(float)
    x['receiving_yards'] = yards[ok].astype(float)
    before = len(x)
    x = x.loc[~x.duplicated(['player_id', 'game_id'], keep=False)]
    dup_game = before - len(x)
    before = len(x)
    x = x.loc[~x.duplicated(['player_id', 'season', 'week'], keep=False)]
    dup_week = before - len(x)
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    for col, out in [('receptions', 'rec_mu'), ('receiving_yards', 'yard_mu')]:
        x[out] = x.groupby('player_id', sort=False)[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    x = x.loc[x.season.isin([2024, 2025]) & (x.yard_mu >= 10) & (x.rec_mu > 0)].copy()
    return x, {'input_rows': len(d), 'invalid_or_other': int((~ok).sum()),
               'duplicate_game_rows_removed': dup_game, 'duplicate_player_week_rows_removed': dup_week,
               'eligible_player_games': len(x), 'games': int(x.game_id.nunique())}


def joint_probabilities(rec_mu, yard_mu, rho=.15):
    rec_mu, yard_mu = np.asarray(rec_mu, dtype=float), np.asarray(yard_mu, dtype=float)
    if np.any(rec_mu <= 0) or np.any(yard_mu <= 0) or not 0 <= rho < 1:
        raise ValueError('invalid means or correlation')
    a = nbinom.sf(2, n=1/.15, p=1/(1+.15*rec_mu))
    b = gamma.sf(39.5, a=1/.64**2, scale=yard_mu*.64**2)
    # Plackett identity: integrate the bivariate normal density over correlation.
    # Gauss-Legendre integration is deterministic and avoids stochastic CDF routines.
    nodes, weights = roots_legendre(32)
    r = rho * (nodes + 1) / 2
    x = ndtri(np.clip(a, 1e-14, 1-1e-14))[:, None]
    y = ndtri(np.clip(b, 1e-14, 1-1e-14))[:, None]
    density = np.exp(-(x*x - 2*r*x*y + y*y)/(2*(1-r*r))) / (2*np.pi*np.sqrt(1-r*r))
    base = a*b
    candidate = base + rho/2 * (density @ weights)
    return a, b, base, candidate


def holm(p):
    p = np.asarray(p)
    order = np.argsort(p)
    out = np.empty(len(p))
    last = 0.
    for rank, i in enumerate(order):
        last = max(last, min(1., (len(p)-rank)*p[i]))
        out[i] = last
    return out


def calculate(x, draws=5000):
    game_idx, ids = pd.factorize(x.game_id, sort=True)
    n_games = len(ids)
    weights = np.random.default_rng(27767).multinomial(n_games, np.full(n_games, 1/n_games), size=draws)
    den = weights @ np.bincount(game_idx, minlength=n_games)
    a, b, base, candidate = joint_probabilities(x.rec_mu.to_numpy(), x.yard_mu.to_numpy())
    hit_a = (x.receptions.to_numpy() >= 3).astype(float)
    hit_b = (x.receiving_yards.to_numpy() >= 40).astype(float)
    truth = hit_a * hit_b
    metrics, ps = [], []
    for name in ('brier', 'log_loss'):
        if name == 'brier':
            loss_a, loss_b = (base-truth)**2, (candidate-truth)**2
        else:
            pa, pb = np.clip(base, .001, .999), np.clip(candidate, .001, .999)
            loss_a = -(truth*np.log(pa)+(1-truth)*np.log1p(-pa))
            loss_b = -(truth*np.log(pb)+(1-truth)*np.log1p(-pb))
        diff = loss_b-loss_a
        mean = float(diff.mean())
        boot = (weights @ np.bincount(game_idx, weights=diff, minlength=n_games))/den
        ps.append((np.count_nonzero(np.abs(boot-mean) >= abs(mean)) + 1)/(draws+1))
        metrics.append({'metric': name, 'baseline': float(loss_a.mean()), 'candidate': float(loss_b.mean()),
                        'difference': mean, 'game_ci_95': [float(v) for v in np.quantile(boot, [.025, .975])]})
    for row, p in zip(metrics, holm(ps)):
        row['holm_p'] = float(p)
    return {'metrics': metrics, 'joint_hit_rate': float(truth.mean()),
            'baseline_mean_p': float(base.mean()), 'candidate_mean_p': float(candidate.mean()),
            'receptions_mean_p': float(a.mean()), 'receptions_hit_rate': float(hit_a.mean()),
            'yards_mean_p': float(b.mean()), 'yards_hit_rate': float(hit_b.mean())}


def main():
    files = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020, 2026)]
    cols = ['player_id', 'game_id', 'season', 'week', 'season_type', 'position', 'receptions', 'receiving_yards']
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    data = pd.concat([pd.read_csv(p, usecols=cols, low_memory=False) for p in files], ignore_index=True)
    x, counts = prepare(data)
    if x.empty:
        raise ValueError('no eligible player-games')
    result = {'prereg': 'round_27767/PREREG.md', 'prereg_commit': 'fe09c89ce',
              'sources_sha256': hashes, 'counts': counts,
              'by_test_season': {str(k): int(v) for k, v in x.groupby('season').size().items()},
              **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

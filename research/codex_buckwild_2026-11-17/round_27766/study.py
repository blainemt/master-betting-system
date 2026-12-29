"""Fixed, historical paper study. Reads local weekly CSV files only."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.stats import gamma, norm

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
THRESHOLDS = (20, 40, 60)
CV = 0.64


def prepare(d):
    yards = pd.to_numeric(d.receiving_yards, errors='coerce')
    week = pd.to_numeric(d.week, errors='coerce')
    season = pd.to_numeric(d.season, errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.isin(['WR', 'TE', 'RB']) & d.player_id.notna()
          & d.game_id.notna() & np.isfinite(yards) & np.isfinite(week) & np.isfinite(season))
    x = d.loc[ok, ['player_id', 'game_id', 'season', 'week', 'receiving_yards']].copy()
    x['season'] = season[ok].astype(int)
    x['week'] = week[ok].astype(int)
    x['receiving_yards'] = yards[ok].astype(float)
    before = len(x)
    x = x.loc[~x.duplicated(['player_id', 'game_id'], keep=False)]
    duplicate_game = before - len(x)
    before = len(x)
    x = x.loc[~x.duplicated(['player_id', 'season', 'week'], keep=False)]
    duplicate_week = before - len(x)
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    x['mu'] = x.groupby('player_id', sort=False)['receiving_yards'].transform(
        lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    y = x.loc[x.season.isin([2024, 2025]) & (x.mu >= 10)].copy()
    return y, {'input_rows': len(d), 'invalid_or_other': int((~ok).sum()),
               'duplicate_game_rows_removed': duplicate_game,
               'duplicate_player_week_rows_removed': duplicate_week,
               'eligible_player_games': len(y), 'games': int(y.game_id.nunique())}


def probabilities(mu, threshold):
    mu = np.asarray(mu, dtype=float)
    if np.any(mu <= 0):
        raise ValueError('positive means required')
    return norm.sf(threshold - .5, loc=mu, scale=CV * mu), gamma.sf(
        threshold - .5, a=1 / CV**2, scale=mu * CV**2)


def holm(p):
    p = np.asarray(p)
    order = np.argsort(p)
    out = np.empty(len(p))
    previous = 0.0
    for rank, i in enumerate(order):
        previous = max(previous, min(1.0, (len(p) - rank) * p[i]))
        out[i] = previous
    return out


def calculate(x, draws=5000):
    games, ids = pd.factorize(x.game_id, sort=True)
    ng = len(ids)
    weights = np.random.default_rng(27766).multinomial(ng, np.full(ng, 1 / ng), size=draws)
    denominator = weights @ np.bincount(games, minlength=ng)
    results, ps = [], []
    for threshold in THRESHOLDS:
        truth = (x.receiving_yards.to_numpy() >= threshold).astype(float)
        baseline, candidate = probabilities(x.mu.to_numpy(), threshold)
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                la, lb = (baseline-truth)**2, (candidate-truth)**2
            else:
                a, b = np.clip(baseline, .001, .999), np.clip(candidate, .001, .999)
                la = -(truth*np.log(a) + (1-truth)*np.log1p(-a))
                lb = -(truth*np.log(b) + (1-truth)*np.log1p(-b))
            diff = lb-la
            boot = (weights @ np.bincount(games, weights=diff, minlength=ng)) / denominator
            ps.append(min(1.0, 2 * (min(np.count_nonzero(boot <= 0), np.count_nonzero(boot >= 0)) + 1) / (draws + 1)))
            results.append({'threshold': threshold, 'metric': metric, 'n': len(x),
                            'baseline': float(la.mean()), 'candidate': float(lb.mean()),
                            'difference': float(diff.mean()),
                            'game_ci_95': [float(v) for v in np.quantile(boot, [.025, .975])]})
        band = (candidate >= .7) & (candidate <= .9)
        results.append({'threshold': threshold, 'metric': 'candidate_band_70_90_inclusive_descriptive',
                        'n': int(band.sum()), 'mean_p': float(candidate[band].mean()) if band.any() else None,
                        'hit_rate': float(truth[band].mean()) if band.any() else None})
    adjusted = iter(holm(ps))
    for row in results:
        if row['metric'] != 'candidate_band_70_90_inclusive_descriptive':
            row['holm_p'] = float(next(adjusted))
    return results


def main():
    files = [ROOT / 'data/raw' / f'nfl_week_{year}.csv' for year in range(2020, 2026)]
    cols = ['player_id', 'game_id', 'season', 'week', 'season_type', 'position', 'receiving_yards']
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    data = pd.concat([pd.read_csv(p, usecols=cols, low_memory=False) for p in files], ignore_index=True)
    x, counts = prepare(data)
    if not len(x):
        raise ValueError('no eligible player-games')
    result = {'prereg': 'round_27766/PREREG.md', 'sources_sha256': hashes, 'counts': counts,
              'by_test_season': {str(k): int(v) for k, v in x.groupby('season').size().items()},
              'results': calculate(x)}
    (OUT / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

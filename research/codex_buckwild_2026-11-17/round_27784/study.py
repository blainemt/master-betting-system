"""Fixed prior-only minutes-recency comparison; research only."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'data/nba_factors/player_features.pkl'
LOOK = ROOT / 'research/codex_manager/look_ledger/NBA_R27784_MINUTES_RECENCY_LOOK.jsonl'
COMMIT = 'aa65bb118'


def weighted_mean(values):
    # The initial shifted window contains a leading NaN; it is not an appearance.
    values = values[np.isfinite(values)]
    if not len(values):
        return float('nan')
    weights = np.exp2((np.arange(len(values)) - len(values) + 1) / 4)
    return float(np.dot(values, weights) / weights.sum())


def prepare(data):
    d = data[['gid', 'pid', 'date', 'season', 'dnp', 'min']].copy()
    d['date'] = pd.to_datetime(d.date, errors='coerce', utc=True).dt.normalize()
    for col in ('season', 'dnp', 'min'):
        d[col] = pd.to_numeric(d[col], errors='coerce')
    valid = (d.season.isin([2023, 2024, 2025]) & d.dnp.eq(0)
             & d[['gid', 'pid', 'date']].notna().all(axis=1)
             & np.isfinite(d['min']) & (d['min'] > 0))
    x = d.loc[valid].copy()
    counts = {'input_rows': len(d), 'invalid_or_other_rows': int((~valid).sum())}
    for keys, name in [(['pid', 'gid'], 'duplicate_player_game_rows_removed'),
                       (['pid', 'date'], 'duplicate_player_date_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[name] = n - len(x)
    x = x.sort_values(['pid', 'date', 'gid'], kind='stable')
    grp = x.groupby('pid', sort=False)['min']
    x['mu'] = grp.transform(lambda s: s.shift().rolling(10, min_periods=7).mean())
    x['recent_mu'] = grp.transform(lambda s: s.shift().rolling(10, min_periods=7).apply(weighted_mean, raw=True))
    x['sigma'] = grp.transform(lambda s: s.shift().rolling(10, min_periods=7).std()).clip(lower=4.)
    n = len(x)
    x = x.loc[x.season.isin([2024, 2025]) & x[['mu', 'recent_mu', 'sigma']].notna().all(axis=1)].copy()
    counts['not_evaluation_or_insufficient_history'] = n - len(x)
    return x, counts


def holm(ps):
    values = np.asarray(ps); order = np.argsort(values); result = np.empty(len(values)); previous = 0.
    for rank, i in enumerate(order):
        previous = max(previous, min(1., (len(values)-rank)*values[i])); result[i] = previous
    return result


def calculate(x, draws=5000):
    if x.empty:
        raise ValueError('no eligible player appearances')
    ids, games = pd.factorize(x.gid, sort=True)
    ng = len(games)
    if ng < 2:
        raise ValueError('at least two games required')
    rng = np.random.default_rng(27784)
    weights = rng.multinomial(ng, np.full(ng, 1/ng), size=draws)
    den = weights @ np.bincount(ids, minlength=ng)
    metrics, descriptions, ps = [], [], []
    for threshold in (20, 30):
        y = (x['min'].to_numpy() >= threshold).astype(float)
        baseline = norm.sf(threshold, loc=x.mu.to_numpy(), scale=x.sigma.to_numpy())
        candidate = norm.sf(threshold, loc=x.recent_mu.to_numpy(), scale=x.sigma.to_numpy())
        band = (candidate >= .70) & (candidate <= .90)
        descriptions.append({'threshold_minutes': threshold, 'baseline_mean': float(baseline.mean()),
                             'candidate_mean': float(candidate.mean()), 'hit_rate': float(y.mean()),
                             'candidate_70_90': {'n': int(band.sum()),
                                'mean': float(candidate[band].mean()) if band.any() else None,
                                'hit_rate': float(y[band].mean()) if band.any() else None}})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                a, b = (baseline-y)**2, (candidate-y)**2
            else:
                p, q = np.clip(baseline, .001, .999), np.clip(candidate, .001, .999)
                a = -(y*np.log(p) + (1-y)*np.log1p(-p))
                b = -(y*np.log(q) + (1-y)*np.log1p(-q))
            diff = b-a
            point = float(diff.mean())
            boot = (weights @ np.bincount(ids, weights=diff, minlength=ng))/den
            ps.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
            metrics.append({'threshold_minutes': threshold, 'metric': metric,
                            'baseline': float(a.mean()), 'candidate': float(b.mean()),
                            'difference': point, 'game_ci_95': np.quantile(boot, [.025,.975]).tolist()})
    for row, p in zip(metrics, holm(ps)):
        row['holm_p'] = float(p)
    return {'n': len(x), 'games': ng,
            'by_season': {str(k): int(v) for k,v in x.groupby('season').size().items()},
            'descriptive': descriptions, 'metrics': metrics}


def main():
    for path in (OUT/'PREREG.md', LOOK):
        rel = str(path.relative_to(ROOT))
        subprocess.run(['git', 'cat-file', '-e', COMMIT+':'+rel], cwd=ROOT, check=True)
        subprocess.run(['git', 'diff', '--quiet', COMMIT, '--', rel], cwd=ROOT, check=True)
    look = json.loads(LOOK.read_text())
    if look['look_index'] != 1 or look['sample_look_index'] != 2 or look['status'] != 'PLANNED':
        raise ValueError('invalid planned look')
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    x, counts = prepare(pd.read_pickle(SOURCE))
    result = {'prereg_commit': COMMIT, 'source': str(SOURCE.relative_to(ROOT)),
              'source_sha256': digest, 'preparation': counts, **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

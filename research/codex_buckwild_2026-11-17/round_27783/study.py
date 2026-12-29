"""Preregistered playing-time distribution comparison on historical appearances."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import norm, t

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'data/nba_factors/player_features.pkl'
PREREG = OUT / 'PREREG.md'
LOOK = ROOT / 'research/codex_manager/look_ledger/NBA_R27783_MINUTES_DISTRIBUTION_LOOK.jsonl'
COMMIT = '7f25915c8'


def prepare(data):
    d = data[['gid', 'pid', 'date', 'season', 'dnp', 'min']].copy()
    d['date'] = pd.to_datetime(d.date, errors='coerce', utc=True).dt.normalize()
    for key in ['season', 'dnp', 'min']:
        d[key] = pd.to_numeric(d[key], errors='coerce')
    valid = (d.season.isin([2023, 2024, 2025]) & d.dnp.eq(0)
             & d[['gid', 'pid', 'date']].notna().all(axis=1)
             & np.isfinite(d['min']) & (d['min'] > 0))
    x = d.loc[valid].copy()
    counts = {'input_rows': len(d), 'invalid_or_other_rows': int((~valid).sum())}
    for keys, name in [(['pid', 'gid'], 'duplicate_player_game_rows_removed'),
                       (['pid', 'date'], 'duplicate_player_date_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[name] = n-len(x)
    x = x.sort_values(['pid', 'date', 'gid'], kind='stable')
    grp = x.groupby('pid', sort=False)['min']
    x['mu'] = grp.transform(lambda s: s.shift().rolling(10, min_periods=7).mean())
    x['sigma'] = grp.transform(lambda s: s.shift().rolling(10, min_periods=7).std()).clip(lower=4.)
    count_before = len(x)
    x = x.loc[x.season.isin([2024,2025]) & x.mu.notna() & x.sigma.notna()].copy()
    counts['not_evaluation_or_insufficient_history'] = count_before-len(x)
    return x, counts


def holm(ps):
    values = np.asarray(ps); order = np.argsort(values); out = np.empty(len(values)); previous = 0.
    for rank, i in enumerate(order):
        previous = max(previous, min(1., (len(values)-rank)*values[i])); out[i] = previous
    return out


def calculate(x, draws=5000):
    if x.empty:
        raise ValueError('no eligible player appearances')
    ids, games = pd.factorize(x.gid, sort=True)
    ng = len(games)
    if ng < 2:
        raise ValueError('at least two games required')
    rng = np.random.default_rng(27783)
    weights = rng.multinomial(ng, np.full(ng, 1/ng), size=draws)
    den = weights @ np.bincount(ids, minlength=ng)
    metrics, descriptions, ps = [], [], []
    for threshold in (20, 30):
        y = (x['min'].to_numpy() >= threshold).astype(float)
        baseline = norm.sf(threshold, loc=x.mu.to_numpy(), scale=x.sigma.to_numpy())
        candidate = t.sf(threshold, df=4, loc=x.mu.to_numpy(), scale=x.sigma.to_numpy()/np.sqrt(2))
        band = (candidate >= .70) & (candidate <= .90)
        descriptions.append({'threshold_minutes':threshold, 'baseline_mean':float(baseline.mean()),
                             'candidate_mean':float(candidate.mean()), 'hit_rate':float(y.mean()),
                             'candidate_70_90':{'n':int(band.sum()),
                               'mean':float(candidate[band].mean()) if band.any() else None,
                               'hit_rate':float(y[band].mean()) if band.any() else None}})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                a, b = (baseline-y)**2, (candidate-y)**2
            else:
                p, q = np.clip(baseline,.001,.999), np.clip(candidate,.001,.999)
                a, b = -(y*np.log(p)+(1-y)*np.log1p(-p)), -(y*np.log(q)+(1-y)*np.log1p(-q))
            diff = b-a
            point = float(diff.mean())
            boot = (weights @ np.bincount(ids, weights=diff, minlength=ng))/den
            ps.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
            metrics.append({'threshold_minutes':threshold, 'metric':metric,
                            'baseline':float(a.mean()), 'candidate':float(b.mean()),
                            'difference':point, 'game_ci_95':np.quantile(boot,[.025,.975]).tolist()})
    for row, p in zip(metrics, holm(ps)):
        row['holm_p'] = float(p)
    return {'n':len(x), 'games':ng, 'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
            'descriptive':descriptions, 'metrics':metrics}


def main():
    for path in (PREREG, LOOK):
        rel = str(path.relative_to(ROOT))
        subprocess.run(['git','cat-file','-e', COMMIT+':'+rel], cwd=ROOT, check=True)
        subprocess.run(['git','diff','--quiet', COMMIT, '--', rel], cwd=ROOT, check=True)
    look = json.loads(LOOK.read_text())
    if look['look_index'] != 1 or look['status'] != 'PLANNED':
        raise ValueError('invalid preregistration')
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    data = pd.read_pickle(SOURCE)
    x, counts = prepare(data)
    result = {'prereg_commit':COMMIT, 'source':str(SOURCE.relative_to(ROOT)),
              'source_sha256':digest, 'preparation':counts, **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()

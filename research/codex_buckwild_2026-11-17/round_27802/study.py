"""One registered, historical kickoff-return distribution comparison."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import poisson, nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PREREG = 'research/codex_buckwild_2026-11-17/round_27802/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NFL_R27802_KICKOFF_RETURN_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NFL_R27802_KICKOFF_RETURN_SCORED.jsonl'
COMMIT = '992dfa850'
COLS = ['player_id', 'game_id', 'season', 'week', 'season_type', 'punt_returns', 'kickoff_returns']


def prior_means(d):
    d = d[COLS].copy()
    for c in ('season', 'week', 'punt_returns', 'kickoff_returns'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    valid = (d.season_type.eq('REG') & d.player_id.notna() & d.game_id.notna()
             & d.season.isin(range(2020, 2024)) & d.week.between(1, 18))
    for c in ('season', 'week', 'punt_returns', 'kickoff_returns'):
        valid &= np.isfinite(d[c]) & d[c].ge(0) & d[c].eq(np.floor(d[c]))
    x = d.loc[valid].copy()
    for cols in (['player_id', 'game_id'], ['player_id', 'season', 'week']):
        x = x.loc[~x.duplicated(cols, keep=False)].copy()
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    x['mu'] = x.groupby('player_id', sort=False).kickoff_returns.transform(
        lambda s: s.shift().rolling(8, min_periods=5).mean())
    return x[['player_id', 'game_id', 'mu']]


def forecasts(mu, threshold):
    mu = np.asarray(mu, dtype=float)
    if not np.isfinite(mu).all() or (mu < 0).any():
        raise ValueError('invalid mean')
    return poisson.sf(threshold-1, mu), nbinom.sf(threshold-1, 2, 2/(2+mu))


def calculate(x):
    codes, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 2 or x.empty: raise ValueError('insufficient games')
    counts = np.bincount(codes, minlength=n)
    scores, sums, desc = [], [], []
    for threshold in (1, 2):
        y = (x.kickoff_returns.to_numpy() >= threshold).astype(float)
        a, b = forecasts(x.mu.to_numpy(), threshold)
        mask = (b >= .7) & (b <= .9)
        desc.append({'threshold': threshold, 'baseline_mean': float(a.mean()),
                     'candidate_mean': float(b.mean()), 'hit_rate': float(y.mean()),
                     'band_70_90': {'n': int(mask.sum()),
                         'mean_p': float(b[mask].mean()) if mask.any() else None,
                         'hit_rate': float(y[mask].mean()) if mask.any() else None}})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                la, lb = (a-y)**2, (b-y)**2
            else:
                aa, bb = np.clip(a, .001, .999), np.clip(b, .001, .999)
                la = -(y*np.log(aa)+(1-y)*np.log1p(-aa))
                lb = -(y*np.log(bb)+(1-y)*np.log1p(-bb))
            d = lb-la
            scores.append({'threshold': threshold, 'metric': metric,
                           'baseline': float(la.mean()), 'candidate': float(lb.mean()),
                           'difference': float(d.mean())})
            sums.append(np.bincount(codes, weights=d, minlength=n))
    sums = np.column_stack(sums)
    points = np.array([s['difference'] for s in scores])
    rng = np.random.default_rng(27802)
    boot = np.empty((5000, 4))
    for i in range(len(boot)):
        indices = rng.integers(0, n, n)
        boot[i] = sums[indices].sum(axis=0)/counts[indices].sum()
    p = (1+(np.abs(boot-points) >= np.abs(points)).sum(axis=0))/(len(boot)+1)
    adjusted = np.empty(4); last = 0.
    for rank, j in enumerate(np.argsort(p)):
        last = max(last, min(1., (4-rank)*p[j])); adjusted[j] = last
    for j, s in enumerate(scores):
        s.update(ci95=np.quantile(boot[:, j], [.025, .975]).tolist(), holm_p=float(adjusted[j]))
    return {'n':len(x), 'games':n, 'players':int(x.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in x.season.value_counts().sort_index().items()},
            'scores':scores, 'descriptive':desc}


def main():
    if SCORED.exists() or (HERE/'results.json').exists(): raise RuntimeError('already scored')
    for name in (PREREG, LOOK):
        if subprocess.check_output(['git','show',f'{COMMIT}:{name}'], cwd=ROOT) != (ROOT/name).read_bytes():
            raise RuntimeError('uncommitted or modified registration')
    plan = json.loads((ROOT/LOOK).read_text())
    if plan['status'] != 'PLANNED' or plan['sample_look_index'] != 3: raise RuntimeError('bad registration')
    prev = json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_27801/results.json').read_text())
    paths = [ROOT/f'data/raw/nfl_week_{year}.csv' for year in range(2020, 2024)]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    if hashes != prev['input_sha256']: raise RuntimeError('source mismatch')
    spec = importlib.util.spec_from_file_location('r27801', ROOT/'research/codex_buckwild_2026-11-17/round_27801/study.py')
    prior = importlib.util.module_from_spec(spec); spec.loader.exec_module(prior)
    data = pd.concat([pd.read_csv(p, usecols=COLS, low_memory=False) for p in paths], ignore_index=True)
    x, exclusions = prior.prepare(data)
    if exclusions != prev['exclusions'] or len(x) != prev['n'] or x.game_id.nunique() != prev['games'] or x.player_id.nunique() != prev['players']:
        raise RuntimeError('registered sample mismatch')
    x = x.merge(prior_means(data), on=['player_id', 'game_id'], how='left', validate='one_to_one')
    if x.mu.isna().any(): raise RuntimeError('missing prior means')
    res = calculate(x)
    res.update(exclusions=exclusions, input_sha256=hashes, prereg_commit=COMMIT)
    with (HERE/'results.json').open('x') as f: json.dump(res, f, indent=2, allow_nan=False); f.write('\n')
    entry = {'record_type':'scored_look', 'status':'SCORED', 'round':27802,
             'family_id':plan['family_id'], 'family_look_index':1, 'sample_id':plan['sample_id'],
             'sample_look_index':3, 'max_scored_looks':3, 'prereg_commit':COMMIT,
             'n':res['n'], 'games':res['games'], 'holm_p':[s['holm_p'] for s in res['scores']],
             'report':'research/codex_buckwild_2026-11-17/round_27802/REPORT.md',
             'results':'research/codex_buckwild_2026-11-17/round_27802/results.json',
             'note':'Third and final look on returner sample; exposed history, no prices or promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(entry, sort_keys=True)+'\n')
    print(json.dumps(res, indent=2))

if __name__ == '__main__': main()

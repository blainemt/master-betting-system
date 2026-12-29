"""Registered historical, paper-only defensive back interception recency comparison."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PREREG = 'research/codex_buckwild_2026-11-17/round_27795/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NFL_R27795_DB_INT_RECENCY_LOOK.jsonl'
COMMIT = '0ad8a9c18'


def recent_mean(x):
    x = x[np.isfinite(x)]
    weights = 2.0 ** (-np.arange(len(x)-1, -1, -1) / 4)
    return float(np.dot(x, weights) / weights.sum())


def prepare(d):
    solo = pd.to_numeric(d.def_interceptions, errors='coerce')
    pass_defended = pd.to_numeric(d.def_pass_defended, errors='coerce')
    season = pd.to_numeric(d.season, errors='coerce')
    week = pd.to_numeric(d.week, errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.isin(['CB', 'DB', 'FS', 'S', 'SAF', 'SS']) & d.player_id.notna()
          & d.game_id.notna() & np.isfinite(solo)
          & (solo >= 0) & (solo == np.floor(solo)) & np.isfinite(pass_defended)
          & (pass_defended >= 0) & (pass_defended == np.floor(pass_defended)) & np.isfinite(season) & np.isfinite(week)
          & (season == np.floor(season)) & (week == np.floor(week)))
    x = d.loc[ok, ['player_id', 'game_id', 'season', 'week']].copy()
    x['season'], x['week'] = season[ok].astype(int), week[ok].astype(int)
    x['pass_count'] = solo[ok].astype(float)
    n = len(x)
    x = x.loc[~x.duplicated(['player_id', 'game_id'], keep=False)].copy()
    dup_game = n - len(x)
    n = len(x)
    x = x.loc[~x.duplicated(['player_id', 'season', 'week'], keep=False)].copy()
    dup_week = n - len(x)
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    group = x.groupby('player_id', sort=False).pass_count
    x['mu_base'] = group.transform(lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    x['mu_recent'] = group.transform(lambda s: s.shift(1).rolling(8, min_periods=5).apply(recent_mean, raw=True))
    x = x.loc[x.season.isin([2024, 2025]) & x.mu_base.notna()].copy()
    counts = {'input_rows':len(d), 'invalid_or_other_rows':int((~ok).sum()),
              'duplicate_game_rows_removed':dup_game, 'duplicate_week_rows_removed':dup_week,
              'eligible_player_games':len(x), 'games':int(x.game_id.nunique()),
              'players':int(x.player_id.nunique())}
    return x, counts


def probabilities(mu, threshold):
    mu = np.asarray(mu, dtype=float)
    if not np.isfinite(mu).all() or (mu < 0).any():
        raise ValueError('invalid mean')
    shape = 1/.15
    p = nbinom.sf(threshold-1, shape, shape/(shape+mu))
    return np.where(mu == 0, .001, p)


def holm(p):
    order = np.argsort(p)
    out = np.empty(len(p))
    prev = 0.
    for rank, i in enumerate(order):
        prev = max(prev, min(1., (len(p)-rank)*p[i]))
        out[i] = prev
    return out


def calculate(x, draws=5000):
    codes, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 2:
        raise ValueError('insufficient games')
    w = np.random.default_rng(27795).multinomial(n, np.full(n, 1/n), size=draws)
    denom = w @ np.bincount(codes, minlength=n)
    rows, pvalues, calibration = [], [], []
    for threshold in (1,):
        y = (x.pass_count.to_numpy() >= threshold).astype(float)
        a, b = probabilities(x.mu_base.to_numpy(), threshold), probabilities(x.mu_recent.to_numpy(), threshold)
        band = (b >= .70) & (b <= .90)
        calibration.append({'threshold':threshold, 'baseline_mean_p':float(a.mean()),
                            'candidate_mean_p':float(b.mean()), 'hit_rate':float(y.mean()),
                            'candidate_band_70_90':{'n':int(band.sum()),
                            'mean_p':float(b[band].mean()) if band.any() else None,
                            'hit_rate':float(y[band].mean()) if band.any() else None}})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                la, lb = (a-y)**2, (b-y)**2
            else:
                aa, bb = np.clip(a,.001,.999), np.clip(b,.001,.999)
                la = -(y*np.log(aa)+(1-y)*np.log1p(-aa))
                lb = -(y*np.log(bb)+(1-y)*np.log1p(-bb))
            delta = lb-la
            estimate = float(delta.mean())
            boot = (w @ np.bincount(codes, weights=delta, minlength=n))/denom
            pvalues.append((1 + np.count_nonzero(np.abs(boot-estimate) >= abs(estimate)))/(draws+1))
            rows.append({'threshold':threshold, 'metric':metric, 'baseline':float(la.mean()),
                         'candidate':float(lb.mean()), 'difference':estimate,
                         'game_ci_95':[float(v) for v in np.quantile(boot,[.025,.975])]})
    for row, p in zip(rows, holm(pvalues)):
        row['holm_p'] = float(p)
    return rows, calibration


def main():
    if (HERE/'results.json').exists() or (ROOT/'research/codex_manager/look_ledger/NFL_R27795_DB_INT_RECENCY_SCORED.jsonl').exists():
        raise RuntimeError('already scored')
    for path in (PREREG, LOOK):
        if subprocess.check_output(['git','show',COMMIT+':'+path], cwd=ROOT) != (ROOT/path).read_bytes():
            raise RuntimeError('pre-score committed protocol mismatch')
    if json.loads((ROOT/LOOK).read_text())['status'] != 'PLANNED':
        raise RuntimeError('missing planned look')
    paths = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    cols = ['player_id','game_id','season','week','season_type','position','def_pass_defended','def_interceptions']
    d = pd.concat([pd.read_csv(p, usecols=cols, low_memory=False) for p in paths], ignore_index=True)
    x, counts = prepare(d)
    old = json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_27793/results.json').read_text())
    if counts['eligible_player_games'] != old['counts']['eligible_player_games'] or counts['games'] != old['counts']['games'] or hashes != old['sources_sha256']:
        raise RuntimeError('R27793 cohort counts or source hashes changed; do not score')
    # Independently reconstruct the old study's eligibility on the same input.
    import importlib.util
    spec = importlib.util.spec_from_file_location('r27793_study', ROOT/'research/codex_buckwild_2026-11-17/round_27793/study.py')
    old_study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old_study)
    old_x, _ = old_study.prepare(d)
    new_ids = set(zip(x.player_id, x.game_id))
    old_ids = set(zip(old_x.player_id, old_x.game_id))
    if len(new_ids) != len(x) or new_ids != old_ids:
        raise RuntimeError('eligible identities differ from prior sample; do not score')
    rows, calibration = calculate(x)
    result = {'prereg_commit':COMMIT, 'sources_sha256':hashes, 'counts':counts,
              'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
              'results':rows, 'calibration':calibration}
    with (HERE/'results.json').open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()

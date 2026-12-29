"""Registered final exposed-sample comparison; local historical files only."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import warnings

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.exceptions import ConvergenceWarning

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27806_DL_SACK_ISOTONIC_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27806_DL_SACK_ISOTONIC_SCORED.jsonl'
SAMPLE = 'NFL-DL-TOP2-JOINT-SACKS-2024-2025-WEEKLY'
FAMILY = 'nfl|defensive_linemen_sack_marginal|walkforward_platt_gamma_poisson'
COMMIT = '2444b48bf'
PREVIOUS = ROOT / 'research/codex_buckwild_2026-11-17/round_27796'
spec = importlib.util.spec_from_file_location('previous', PREVIOUS / 'study.py')
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def check_custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Already scored; do not rerun')
    for path in (HERE / 'PREREG.md', LOOK):
        committed = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('Registration differs from committed protocol')
    rec = json.loads(LOOK.read_text())
    if rec['sample_id'] != SAMPLE or rec['family_id'] != FAMILY or rec['status'] != 'PLANNED':
        raise RuntimeError('Unexpected registration')
    sample_count = family_count = 0
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row.get('record_type') == 'scored_look' and row.get('status') == 'SCORED':
                sample_count += row.get('sample_id') == SAMPLE
                family_count += row.get('family_id') == FAMILY
    if (sample_count, family_count) != (2, 1):
        raise RuntimeError(f'Unexpected prior look counts {sample_count}, {family_count}')


def forecast(x):
    # The existing implementation produces the same earlier-week Platt comparator.
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        fitted, folds = previous.forecast(x)
    raw = x.copy()
    raw['p'] = np.clip(1 - (1 + raw.mu.to_numpy() / 4) ** -4, .001, .999)
    raw['y'] = (raw.credits >= 1).astype(int)
    fitted['iso'] = np.nan
    sizes = []
    for season, week in sorted(set(map(tuple, fitted[['season', 'week']].to_numpy()))):
        train = raw.loc[(raw.season < season) | ((raw.season == season) & (raw.week < week))]
        mask = (fitted.season == season) & (fitted.week == week)
        if len(train) < 100 or train.y.nunique() != 2:
            raise ValueError('Insufficient earlier-week training')
        iso = IsotonicRegression(increasing=True, out_of_bounds='clip', y_min=0, y_max=1)
        iso.fit(train.p, train.y)
        fitted.loc[mask, 'iso'] = iso.predict(fitted.loc[mask, 'base'])
        sizes.append(len(train))
    if fitted.iso.isna().any() or not len(fitted):
        raise ValueError('Incomplete forecasts')
    return fitted, folds, sizes


def score(x):
    y = x.y.to_numpy(dtype=float)
    a, b = x.candidate.to_numpy(), x.iso.to_numpy()
    codes, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 2:
        raise ValueError('Too few games')
    weights = np.random.default_rng(27806).multinomial(n, np.full(n, 1/n), size=5000)
    denominator = weights @ np.bincount(codes, minlength=n)
    rows, ps = [], []
    for name in ('brier', 'log_loss'):
        if name == 'brier':
            la, lb = (a-y)**2, (b-y)**2
        else:
            pa, pb = np.clip(a, .001, .999), np.clip(b, .001, .999)
            la = -(y*np.log(pa)+(1-y)*np.log1p(-pa))
            lb = -(y*np.log(pb)+(1-y)*np.log1p(-pb))
        d = lb - la
        estimate = float(d.mean())
        boot = weights @ np.bincount(codes, weights=d, minlength=n) / denominator
        ps.append((1 + np.count_nonzero(abs(boot-estimate) >= abs(estimate))) / 5001)
        rows.append({'metric': name, 'platt': float(la.mean()), 'isotonic': float(lb.mean()),
                     'difference': estimate, 'ci95': np.quantile(boot, [.025,.975]).tolist()})
    running = 0
    for rank, index in enumerate(np.argsort(ps)):
        running = max(running, min(1, (len(ps)-rank)*ps[index]))
        rows[index]['holm_p'] = float(running)
    band = (b >= .7) & (b <= .9)
    return {'metrics':rows, 'platt_mean':float(a.mean()), 'isotonic_mean':float(b.mean()),
            'hit_rate':float(y.mean()), 'hits':int(y.sum()),
            'band_70_90':{'n':int(band.sum()), 'mean':float(b[band].mean()) if band.any() else None,
                          'hit_rate':float(y[band].mean()) if band.any() else None}}


def main():
    check_custody()
    files = [ROOT / 'data/raw' / f'nfl_week_{year}.csv' for year in range(2020, 2026)]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    old = json.loads((PREVIOUS/'results.json').read_text())
    if hashes != old['sources_sha256']:
        raise ValueError('Historical sources changed')
    cols = ['player_id','game_id','team','season','week','season_type','position','def_sacks']
    data = pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files], ignore_index=True)
    x, exclusions = previous.prepare(data)
    spec2 = importlib.util.spec_from_file_location('joint', ROOT/'research/codex_buckwild_2026-11-17/round_27773/study.py')
    joint = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(joint)
    pairs, _ = joint.prepare(data)
    actual = x[x.season.isin([2024,2025])]
    identities = set(map(tuple, actual[['game_id','team','player_id']].to_numpy()))
    expected = {(r.game_id, r.team, getattr(r, f'player_id_{i}')) for r in pairs.itertuples(index=False) for i in (1,2)}
    if identities != expected or len(actual) != 2170 or len(pairs) != 1085 or actual.game_id.nunique() != 544:
        raise ValueError('Selected sample differs from earlier study')
    predictions, folds, sizes = forecast(x)
    result = score(predictions)
    for metric in result['metrics']:
        old_metric = next(row for row in old['metrics'] if row['metric'] == metric['metric'])
        if not np.isclose(metric['platt'], old_metric['candidate'], rtol=0, atol=1e-12):
            raise ValueError('Platt comparator differs from R27796')
    result.update({'prereg_commit':COMMIT,'sources_sha256':hashes,'exclusions':exclusions,
                   'n_player_games':len(predictions),'n_games':int(predictions.game_id.nunique()),
                   'n_players':int(predictions.player_id.nunique()),'folds':len(folds),
                   'training_rows_min':min(sizes),'training_rows_max':max(sizes),
                   'rows_by_season':{str(k):int(v) for k,v in predictions.groupby('season').size().items()}})
    with (HERE/'results.json').open('x') as f:
        json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()

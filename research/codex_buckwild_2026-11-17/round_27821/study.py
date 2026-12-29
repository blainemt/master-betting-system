"""One-shot historical study of fixed shrinkage for nonstarter hit probabilities."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'MLB_R27821_NONSTARTER_HITS_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27821_NONSTARTER_HITS_SCORED.jsonl'
AMENDMENT = LEDGER / 'MLB_R27821_NONSTARTER_HITS_AMENDMENT.jsonl'
PRIOR = LEDGER / 'MLB_R27821_NONSTARTER_PRIOR_OVERLAP.jsonl'
FAMILY = 'mlb|nonstarter_batter_any_hit|fixed_beta_shrink_prior10'
SAMPLE = 'MLB-NONSTARTER-HITS-2024-2025-PRIOR10'
COMMIT = '41e580ad8'
AMEND_COMMIT = '0ebe26158'
GAMES = ['game_pk', 'season', 'official_date', 'game_type', 'status']
BATS = ['game_pk', 'player_id', 'starter', 'plateAppearances', 'hits']


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Already scored; do not repeat')
    for path in (HERE / 'PREREG.md', LOOK):
        committed = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('Registration is not the committed protocol')
    record = json.loads(LOOK.read_text())
    if (record['status'], record['family_id'], record['sample_id']) != ('PLANNED', FAMILY, SAMPLE):
        raise RuntimeError('Invalid registration')
    for path in (HERE / 'PREREG_ADDENDUM.md', AMENDMENT, PRIOR):
        committed = subprocess.check_output(['git', 'show', f'{AMEND_COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('Amendment is not committed')
    amendment, prior = json.loads(AMENDMENT.read_text()), json.loads(PRIOR.read_text())
    if (amendment['sample_id'], amendment['sample_look_index'], prior['sample_id'], prior['sample_look_index']) != (SAMPLE, 2, SAMPLE, 1):
        raise RuntimeError('Invalid overlapping sample count')
    for ident in (FAMILY, SAMPLE):
        match = subprocess.run(['rg', '-l', '-F', ident, str(LEDGER), '-g', '*SCORED.jsonl'],
                               capture_output=True, text=True)
        if match.returncode not in (0, 1) or match.stdout.strip():
            raise RuntimeError('Prior scored family/sample or ledger search failure')


def prepare(games, batters):
    g = games[GAMES].copy()
    for col in ['game_pk', 'season']:
        g[col] = pd.to_numeric(g[col], errors='coerce')
    g['date'] = pd.to_datetime(g.official_date, errors='coerce', utc=True).dt.normalize()
    valid = (g.season.isin(range(2022, 2026)) & g.game_type.eq('R') &
             g.status.astype('string').str.lower().eq('final').fillna(False) &
             g.date.notna() & g.date.dt.year.eq(g.season) & np.isfinite(g.game_pk) &
             g.game_pk.gt(0) & g.game_pk.eq(np.floor(g.game_pk)))
    counts = {'game_rows': len(g), 'invalid_game_rows': int((~valid).sum())}
    g = g.loc[valid].copy()
    duplicate = g.duplicated('game_pk', keep=False)
    counts['duplicate_game_rows'] = int(duplicate.sum())
    g = g.loc[~duplicate, ['game_pk', 'season', 'date']]

    b = batters[BATS].copy()
    for col in BATS:
        b[col] = pd.to_numeric(b[col], errors='coerce')
    valid = b.starter.eq(0)
    for col in ('game_pk', 'player_id', 'plateAppearances', 'hits'):
        valid &= np.isfinite(b[col]) & b[col].ge(0) & b[col].eq(np.floor(b[col]))
    valid &= b.game_pk.gt(0) & b.player_id.gt(0) & b.plateAppearances.gt(0) & b.hits.le(b.plateAppearances)
    counts['batter_rows'] = len(b)
    counts['starter_or_invalid_rows'] = int((~valid).sum())
    b = b.loc[valid].copy()
    duplicate = b.duplicated(['player_id', 'game_pk'], keep=False)
    counts['duplicate_player_game_rows'] = int(duplicate.sum())
    b = b.loc[~duplicate].merge(g, on='game_pk', how='inner', validate='many_to_one')
    duplicate = b.duplicated(['player_id', 'date'], keep=False)
    counts['duplicate_player_date_rows'] = int(duplicate.sum())
    b = b.loc[~duplicate].sort_values(['player_id', 'date', 'game_pk'], kind='stable')
    b['success'] = b.hits.gt(0).astype(int)
    prior = b.groupby('player_id', sort=False).success
    b['n_prior'] = prior.transform(lambda s: s.shift().rolling(10, min_periods=5).count())
    b['k_prior'] = prior.transform(lambda s: s.shift().rolling(10, min_periods=5).sum())
    out = b.loc[b.season.isin([2024, 2025]) & b.n_prior.ge(5) & b.k_prior.notna()].copy()
    counts['valid_nonstarter_appearances'] = len(b)
    counts['evaluation_appearances'] = len(out)
    return out, counts


def calculate(z, draws=5000, seed=27821):
    if z.empty or draws < 1:
        raise ValueError('No eligible appearances or bootstrap draws')
    codes, games = pd.factorize(z.game_pk, sort=True)
    n_games = len(games)
    if n_games < 2:
        raise ValueError('Too few games')
    n, k = z.n_prior.to_numpy(float), z.k_prior.to_numpy(float)
    if not (np.isfinite(n).all() and np.isfinite(k).all() and ((n >= 5) & (n <= 10) & (k >= 0) & (k <= n)).all()):
        raise ValueError('Invalid history')
    y = z.success.to_numpy(float)
    p, q = (k + .5) / (n + 1), (k + 2) / (n + 10)
    rng = np.random.default_rng(seed)
    # Every draw resamples complete games.
    weights = rng.multinomial(n_games, np.full(n_games, 1 / n_games), size=draws)
    denominator = weights @ np.bincount(codes, minlength=n_games)
    scores, pvals = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            a, b = (p-y)**2, (q-y)**2
        else:
            a = -(y*np.log(p) + (1-y)*np.log1p(-p))
            b = -(y*np.log(q) + (1-y)*np.log1p(-q))
        delta = b-a
        point = float(delta.mean())
        boot = (weights @ np.bincount(codes, weights=delta, minlength=n_games)) / denominator
        pvals.append((1 + np.count_nonzero(np.abs(boot-point) >= abs(point))) / (draws+1))
        scores.append({'metric': metric, 'baseline': float(a.mean()), 'candidate': float(b.mean()),
                       'difference': point, 'ci95': np.quantile(boot, [.025, .975]).tolist()})
    previous = 0.
    for rank, i in enumerate(np.argsort(pvals)):
        previous = max(previous, min(1., (len(pvals)-rank)*pvals[i]))
        scores[i]['holm_p'] = float(previous)
    band = (q >= .70) & (q <= .90)
    return {'n_appearances':len(z), 'n_games':n_games, 'n_players':int(z.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},
            'baseline_mean':float(p.mean()), 'candidate_mean':float(q.mean()), 'hit_rate':float(y.mean()),
            'band_n':int(band.sum()), 'band_mean':float(q[band].mean()) if band.any() else None,
            'band_hit':float(y[band].mean()) if band.any() else None, 'scores':scores}


def hashes(files):
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def main():
    custody()
    files = [ROOT / f'research/mlb_specialist/data/{kind}/{year}.parquet'
             for kind in ('games', 'box_bat') for year in range(2022, 2026)]
    before = hashes(files)
    games = pd.concat([pd.read_parquet(p, columns=GAMES) for p in files[:4]], ignore_index=True)
    bats = pd.concat([pd.read_parquet(p, columns=BATS) for p in files[4:]], ignore_index=True)
    z, counts = prepare(games, bats)
    result = calculate(z)
    if before != hashes(files):
        raise RuntimeError('Source changed while scoring')
    result.update({'source_sha256':before, 'counts':counts, 'prereg_commit':COMMIT, 'amendment_commit':AMEND_COMMIT})
    with (HERE / 'results.json').open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
    entry = {'record_type':'scored_look', 'status':'SCORED', 'round':27821, 'family_id':FAMILY,
             'family_look_index':1, 'sample_id':SAMPLE, 'sample_look_index':2, 'max_scored_looks':3,
             'counts_toward_family_cap':True, 'prereg_commit':COMMIT, 'amendment_commit':AMEND_COMMIT, 'n_games':result['n_games'],
             'n_appearances':result['n_appearances'], 'holm_p':[r['holm_p'] for r in result['scores']],
             'note':'Retrospective nonstarter appearances; exposed history; no prices or promotion.',
             'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),
             'results_path':str((HERE/'results.json').relative_to(ROOT))}
    with SCORED.open('x') as f:
        f.write(json.dumps(entry, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

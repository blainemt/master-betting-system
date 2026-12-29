"""Registered paper-only comparison of relief strikeout recency weights."""
from pathlib import Path
import hashlib
import json
import subprocess
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'MLB_R27816_RELIEF_RECENCY_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27816_RELIEF_RECENCY_SCORED.jsonl'
FAMILY = 'mlb|relief_pitcher_strikeout_count|last10_half_life4_recency_vs_equal_mean'
SAMPLE = 'MLB-RELIEF-STRIKEOUTS-2024-2025-PRIOR10'
COMMIT = '9c5c4583f'
GAMES = ['game_pk', 'season', 'official_date', 'game_type', 'status']
PITCHERS = ['game_pk', 'player_id', 'is_starter', 'strikeOuts']

def recent_mean(a):
    a = a[np.isfinite(a)]
    weights = 2 ** (-np.arange(len(a)-1, -1, -1)/4.)
    return float(np.dot(a, weights)/weights.sum())

def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Already scored; no repeat')
    for path in (HERE / 'PREREG.md', LOOK):
        saved = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if saved != path.read_bytes():
            raise RuntimeError('Registration differs from committed protocol')
    record = json.loads(LOOK.read_text())
    if (record['status'], record['family_id'], record['sample_id']) != ('PLANNED', FAMILY, SAMPLE):
        raise RuntimeError('Invalid planned record')
    for identifier, expected in ((FAMILY, 0), (SAMPLE, 1)):
        result = subprocess.run(['rg', '-l', '-F', identifier, str(LEDGER), '-g', '*SCORED.jsonl'], text=True, capture_output=True)
        if result.returncode not in (0, 1):
            raise RuntimeError('Ledger search failed')
        found = result.stdout.splitlines()
        if len(found) != expected or (identifier == SAMPLE and not found[0].endswith('MLB_R27812_RELIEF_K_SCORED.jsonl')):
            raise RuntimeError('Unexpected prior scored look: ' + str(found))

def prepare(games, pitchers):
    g = games[GAMES].copy()
    g['season'] = pd.to_numeric(g.season, errors='coerce')
    g['game_pk'] = pd.to_numeric(g.game_pk, errors='coerce')
    g['date'] = pd.to_datetime(g.official_date, errors='coerce', utc=True).dt.normalize()
    good = (g.season.isin(range(2022, 2026)) & g.game_type.eq('R') &
            g.status.astype('string').str.lower().eq('final').fillna(False) &
            g.date.notna() & g.date.dt.year.eq(g.season) & np.isfinite(g.game_pk) &
            g.game_pk.gt(0) & g.game_pk.eq(np.floor(g.game_pk)))
    counts = {'game_rows': len(g), 'invalid_game_rows': int((~good).sum())}
    g = g.loc[good].copy()
    dup = g.duplicated('game_pk', keep=False)
    counts['duplicate_game_rows'] = int(dup.sum())
    g = g.loc[~dup, ['game_pk', 'season', 'date']]

    x = pitchers[PITCHERS].copy()
    for col in PITCHERS:
        x[col] = pd.to_numeric(x[col], errors='coerce')
    valid = x.is_starter.eq(0)
    for col in ('game_pk', 'player_id', 'strikeOuts'):
        valid &= np.isfinite(x[col]) & x[col].ge(0) & x[col].eq(np.floor(x[col]))
    valid &= x.game_pk.gt(0) & x.player_id.gt(0)
    counts['pitcher_rows'] = len(x)
    counts['starter_or_invalid_pitcher_rows'] = int((~valid).sum())
    x = x.loc[valid].copy()
    dup = x.duplicated(['player_id', 'game_pk'], keep=False)
    counts['duplicate_pitcher_game_rows'] = int(dup.sum())
    x = x.loc[~dup].merge(g, on='game_pk', how='inner', validate='many_to_one')
    dup = x.duplicated(['player_id', 'date'], keep=False)
    counts['duplicate_pitcher_date_rows'] = int(dup.sum())
    x = x.loc[~dup].sort_values(['player_id', 'date', 'game_pk'], kind='stable')
    x['mu'] = x.groupby('player_id', sort=False).strikeOuts.transform(
        lambda s: s.shift().rolling(10, min_periods=5).mean())
    x['mu_recent'] = x.groupby('player_id', sort=False).strikeOuts.transform(
        lambda s: s.shift().rolling(10, min_periods=5).apply(recent_mean, raw=True))
    z = x.loc[x.season.isin([2024, 2025]) & x.mu.notna() & x.mu_recent.notna()].copy()
    counts['valid_relief_appearances'] = len(x)
    counts['evaluation_appearances'] = len(z)
    return z, counts


def calculate(z, draws=5000):
    if z.empty:
        raise ValueError('No eligible appearances')
    codes, games = pd.factorize(z.game_pk, sort=True)
    n = len(games)
    if n < 2:
        raise ValueError('Too few games')
    rng = np.random.default_rng(27816)
    weights = rng.multinomial(n, np.full(n, 1/n), size=draws)
    denom = weights @ np.bincount(codes, minlength=n)
    scores, description, pvals = [], [], []
    for threshold in (1, 2):
        y = z.strikeOuts.ge(threshold).to_numpy(float)
        def prob(mu):
            return nbinom.sf(threshold-1, 1/.15, (1/.15)/(1/.15+mu))
        p, q = prob(z.mu.to_numpy(float)), prob(z.mu_recent.to_numpy(float))
        band = (q >= .70) & (q <= .90)
        description.append({'threshold': threshold, 'baseline_mean': float(p.mean()),
            'candidate_mean': float(q.mean()), 'hit_rate': float(y.mean()), 'band_n': int(band.sum()),
            'band_mean': float(q[band].mean()) if band.any() else None,
            'band_hit': float(y[band].mean()) if band.any() else None})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                a, b = (p-y)**2, (q-y)**2
            else:
                pp, qq = np.clip(p, .001, .999), np.clip(q, .001, .999)
                a = -(y*np.log(pp)+(1-y)*np.log1p(-pp))
                b = -(y*np.log(qq)+(1-y)*np.log1p(-qq))
            d = b-a
            point = float(d.mean())
            boot = (weights @ np.bincount(codes, weights=d, minlength=n))/denom
            pvals.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
            scores.append({'threshold': threshold, 'metric': metric, 'baseline': float(a.mean()),
                'candidate': float(b.mean()), 'difference': point, 'ci95': np.quantile(boot, [.025,.975]).tolist()})
    last = 0.
    for rank, i in enumerate(np.argsort(pvals)):
        last = max(last, min(1., (len(pvals)-rank)*pvals[i]))
        scores[i]['holm_p'] = float(last)
    return {'n_appearances': len(z), 'n_games': n, 'n_pitchers': int(z.player_id.nunique()),
        'by_season': {str(k): int(v) for k,v in z.groupby('season').size().items()},
        'descriptive': description, 'scores': scores}


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def main():
    custody()
    files = [ROOT / f'research/mlb_specialist/data/{kind}/{year}.parquet'
             for kind in ('games','box_pit') for year in range(2022,2026)]
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in files}
    games = pd.concat([pd.read_parquet(p, columns=GAMES) for p in files[:4]], ignore_index=True)
    pitchers = pd.concat([pd.read_parquet(p, columns=PITCHERS) for p in files[4:]], ignore_index=True)
    z, counts = prepare(games, pitchers)
    result = calculate(z)
    if any(sha(p) != hashes[str(p.relative_to(ROOT))] for p in files):
        raise RuntimeError('Source changed during test')
    result.update(counts=counts, sources_sha256=hashes, prereg_commit=COMMIT)
    with (HERE / 'results.json').open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
    rec = {'record_type':'scored_look', 'status':'SCORED', 'round':27816,
        'family_id':FAMILY, 'family_look_index':1, 'sample_id':SAMPLE, 'sample_look_index':2,
        'max_scored_looks':3, 'counts_toward_family_cap':True, 'prereg_commit':COMMIT,
        'scored_at':datetime.now(timezone.utc).isoformat(), 'n_appearances':result['n_appearances'],
        'n_games':result['n_games'], 'holm_p':[s['holm_p'] for s in result['scores']],
        'report_path':'research/codex_buckwild_2026-11-17/round_27816/REPORT.md',
        'results_path':'research/codex_buckwild_2026-11-17/round_27816/results.json',
        'note':'Second sample look; exposed retrospective appearance sample; no price or promotion.'}
    with SCORED.open('x') as f:
        f.write(json.dumps(rec, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()

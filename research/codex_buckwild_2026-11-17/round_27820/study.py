"""One-shot, preregistered, paper-only batter walks comparison."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'MLB_R27820_BATTER_WALKS_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27820_BATTER_WALKS_SCORED.jsonl'
FAMILY = 'mlb|batter_walk_count|negative_binomial_vs_poisson_prior10'
SAMPLE = 'MLB-BATTER-STRIKEOUTS-2024-2025-PRIOR10'
COMMIT = '808098e61'
GAME_COLS = ['game_pk', 'season', 'official_date', 'game_type', 'status']
BAT_COLS = ['game_pk', 'player_id', 'starter', 'plateAppearances', 'baseOnBalls']

spec = importlib.util.spec_from_file_location('prior_batter_study', ROOT/'research/codex_buckwild_2026-11-17/round_27818/study.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def custody():
    if SCORED.exists() or (HERE/'results.json').exists():
        raise RuntimeError('Look already scored')
    for path in (HERE/'PREREG.md', LOOK):
        committed = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('Registration does not match committed version')
    record = json.loads(LOOK.read_text())
    if (record['status'], record['family_id'], record['sample_id'], record['sample_look_index']) != ('PLANNED', FAMILY, SAMPLE, 3):
        raise RuntimeError('Invalid registration')
    scored = []
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            if obj.get('family_id') == FAMILY:
                raise RuntimeError('Family already scored')
            if obj.get('sample_id') == SAMPLE and obj.get('status') == 'SCORED':
                scored.append(obj)
    if sorted(r.get('sample_look_index') for r in scored) != [1, 2]:
        raise RuntimeError('Overlapping sample does not have exactly two previous scored looks')


def prepare(games, batters):
    # Reuse the committed prior study's row validation and earlier-date history;
    # its generic counter field is supplied the walks value here.
    return prior.prepare(games, batters.rename(columns={'baseOnBalls': 'strikeOuts'}))


def holm(p):
    return prior.holm(p)


def calculate(z, draws=5000):
    if z.empty or not np.isfinite(z.baseline_mu).all() or (z.baseline_mu < 0).any():
        raise ValueError('No valid predictions')
    codes, games = pd.factorize(z.game, sort=True)
    n = len(games)
    if n < 2:
        raise ValueError('Too few independent games')
    weights = np.random.default_rng(27820).multinomial(n, np.full(n, 1/n), size=draws)
    denominator = weights @ np.bincount(codes, minlength=n)
    rows, description, pvalues = [], [], []
    mu = z.baseline_mu.to_numpy(float)
    for threshold in (1, 2):
        y = z.strikeouts.ge(threshold).to_numpy(float)
        p = poisson.sf(threshold-1, mu)
        q = nbinom.sf(threshold-1, 1/.15, (1/.15)/(1/.15 + mu))
        band = (q >= .70) & (q <= .90)
        description.append({'threshold': threshold, 'baseline_mean': float(p.mean()), 'candidate_mean': float(q.mean()), 'hit_rate': float(y.mean()), 'band_n': int(band.sum()), 'band_mean': float(q[band].mean()) if band.any() else None, 'band_hit': float(y[band].mean()) if band.any() else None})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                a, b = (p-y)**2, (q-y)**2
            else:
                pp, qq = np.clip(p,.001,.999), np.clip(q,.001,.999)
                a = -(y*np.log(pp)+(1-y)*np.log1p(-pp))
                b = -(y*np.log(qq)+(1-y)*np.log1p(-qq))
            delta = b-a
            point = float(delta.mean())
            boot = (weights @ np.bincount(codes, weights=delta, minlength=n))/denominator
            pvalues.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
            rows.append({'threshold': threshold, 'metric': metric, 'baseline': float(a.mean()), 'candidate': float(b.mean()), 'difference': point, 'ci95': np.quantile(boot, [.025,.975]).tolist()})
    for row, p in zip(rows, holm(pvalues)):
        row['holm_p'] = float(p)
    return {'n_starts':len(z), 'n_games':n, 'n_batters':int(z.player.nunique()), 'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()}, 'descriptive':description, 'scores':rows}


def hashes(files):
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def main():
    custody()
    files = [ROOT/f'research/mlb_specialist/data/{kind}/{year}.parquet' for kind in ('games','box_bat') for year in range(2022, 2026)]
    before = hashes(files)
    games = pd.concat([pd.read_parquet(p, columns=GAME_COLS) for p in files[:4]], ignore_index=True)
    bats = pd.concat([pd.read_parquet(p, columns=BAT_COLS) for p in files[4:]], ignore_index=True)
    z, counts = prepare(games,bats)
    result = calculate(z)
    if before != hashes(files):
        raise RuntimeError('Input changed while scoring')
    result.update({'source_sha256':before, 'counts':counts, 'prereg_commit':COMMIT})
    (HERE/'results.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    entry = {'record_type':'scored_look','status':'SCORED','family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':3,'max_scored_looks':3,'counts_toward_family_cap':True,'round':27820,'prereg_commit':COMMIT,'n_games':result['n_games'],'n_starts':result['n_starts'],'holm_p':[r['holm_p'] for r in result['scores']],'note':'Third and final conservative look on overlapping batter-start sample; exposed history and different walk outcome; no prices or promotion.','report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'results_path':str((HERE/'results.json').relative_to(ROOT))}
    SCORED.write_text(json.dumps(entry, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

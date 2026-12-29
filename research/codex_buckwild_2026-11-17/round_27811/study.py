"""One preregistered, historical and exposed MLB total-runs comparison."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
PLAN = LEDGER / 'MLB_R27811_GAME_TOTAL_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27811_GAME_TOTAL_SCORED.jsonl'
FAMILY = 'mlb|game_total_runs|shared_gamma_vs_independent_gamma'
SAMPLE = 'MLB-TEAM-RUNS-2024-2025-PRIOR20'
COMMIT = '5b364977b'
PREV = ROOT / 'research/codex_buckwild_2026-11-17/round_27807/study.py'
PREV_RESULT = PREV.with_name('results.json')
spec = importlib.util.spec_from_file_location('previous_mlb_preparation', PREV)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def custody():
    if SCORED.exists() or (OUT / 'results.json').exists():
        raise RuntimeError('This look is already scored')
    for path in (OUT / 'PREREG.md', PLAN):
        committed = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('Protocol or planned look differs from its commit')
    previous = subprocess.check_output(['git', 'show', f'febae164e:{PREV.relative_to(ROOT)}'], cwd=ROOT)
    if previous != PREV.read_bytes():
        raise RuntimeError('Prior preparation code differs from committed version')
    matches = []
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            if entry.get('status', '').upper() == 'SCORED' and (entry.get('family_id') == FAMILY or entry.get('sample_id') == SAMPLE):
                matches.append(path.name)
    if sorted(matches) != sorted(['MLB_R27807_TEAM_RUNS_SCORED.jsonl', 'MLB_R27809_TEAM_JOINT_SCORED.jsonl']):
        raise RuntimeError(f'Unexpected family/sample history: {matches}')


def pair(rows):
    counts = rows.groupby('game').size()
    if not counts.eq(2).all() or rows.duplicated(['game', 'team']).any():
        raise ValueError('Every game must have two distinct teams')
    z = rows.sort_values(['game', 'team'], kind='stable')
    a, b = z.iloc[::2].reset_index(drop=True), z.iloc[1::2].reset_index(drop=True)
    if not (a.game.to_numpy() == b.game.to_numpy()).all() or not (a.season.to_numpy() == b.season.to_numpy()).all():
        raise ValueError('Mismatched game or season')
    return pd.DataFrame({'game': a.game, 'season': a.season, 'mu1': a.mu, 'mu2': b.mu,
                         'total': a.runs + b.runs})


def probabilities(mu1, mu2):
    mu1, mu2 = np.asarray(mu1, float), np.asarray(mu2, float)
    if (mu1.shape != mu2.shape or np.any(~np.isfinite(mu1)) or np.any(~np.isfinite(mu2))
            or np.any(mu1 < 0) or np.any(mu2 < 0)):
        raise ValueError('Invalid team means')
    k = 1 / .15
    p1, p2 = k / (k + mu1), k / (k + mu2)
    # Exact independent convolution through the nine runs below the event threshold.
    below = np.zeros_like(mu1)
    for a in range(10):
        below += nbinom.pmf(a, k, p1) * nbinom.cdf(9 - a, k, p2)
    baseline = 1 - below
    candidate = nbinom.sf(9, k, k / (k + mu1 + mu2))
    return baseline, candidate


def calculate(z, draws=5000):
    if len(z) < 2 or z.game.duplicated().any():
        raise ValueError('Need at least two unique games')
    p, q = probabilities(z.mu1, z.mu2)
    y = (z.total.to_numpy() >= 10).astype(int)
    n = len(z)
    weights = np.random.default_rng(27811).multinomial(n, np.full(n, 1 / n), size=draws)
    results, pvalues = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            a, b = (p-y)**2, (q-y)**2
        else:
            pp, qq = np.clip(p, .001, .999), np.clip(q, .001, .999)
            a = -(y*np.log(pp) + (1-y)*np.log1p(-pp))
            b = -(y*np.log(qq) + (1-y)*np.log1p(-qq))
        delta = b-a
        point = float(delta.mean())
        boot = weights @ delta / n
        pvalues.append((1 + np.count_nonzero(np.abs(boot-point) >= abs(point))) / (draws+1))
        results.append({'metric': metric, 'baseline': float(a.mean()), 'candidate': float(b.mean()),
                        'difference': point, 'ci95': np.quantile(boot, [.025, .975]).tolist()})
    last = 0.
    for rank, i in enumerate(np.argsort(pvalues)):
        last = max(last, min(1., (len(pvalues)-rank)*pvalues[i]))
        results[i]['holm_p'] = float(last)
    band = (q >= .70) & (q <= .90)
    return {'n_games': n, 'by_season': {str(k): int(v) for k, v in z.groupby('season').size().items()},
            'baseline_mean': float(p.mean()), 'candidate_mean': float(q.mean()), 'hit_rate': float(y.mean()),
            'band_70_90': {'n': int(band.sum()), 'mean': float(q[band].mean()) if band.any() else None,
                           'hit_rate': float(y[band].mean()) if band.any() else None}, 'scores': results}


def main():
    custody()
    previous = json.loads(PREV_RESULT.read_text())
    files = [ROOT / f'research/mlb_specialist/data/games/{y}.parquet' for y in range(2022, 2026)]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    if hashes != previous['sources_sha256']:
        raise RuntimeError('Historical source hash differs from round 27807')
    data = pd.concat([pd.read_parquet(p, columns=prior.COLS) for p in files], ignore_index=True)
    rows, counts = prior.prepare(data)
    if counts != previous['counts']:
        raise RuntimeError('Team-game counts differ from round 27807')
    z = pair(rows)
    if len(z) != previous['n_games'] or len(rows) != previous['n_team_games']:
        raise RuntimeError('Evaluation game count differs from round 27807')
    result = calculate(z)
    result.update({'counts': counts, 'sources_sha256': hashes,
                   'preparation_script_sha256': hashlib.sha256(PREV.read_bytes()).hexdigest(), 'prereg_commit': COMMIT})
    with (OUT / 'results.json').open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

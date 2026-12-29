"""Preregistered paper-only same-player lower-tail joint study."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import gamma, nbinom

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PREV = ROOT / 'research/codex_buckwild_2026-11-17/round_27767/study.py'
LOOK = ROOT / 'research/codex_manager/look_ledger/NFL_R27777_REC_YARDS_LOWER_LOOK.jsonl'
PREREG = ROOT / 'research/codex_buckwild_2026-11-17/round_27777/PREREG.md'
spec = importlib.util.spec_from_file_location('prior_study', PREV)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def probabilities(rec_mu, yard_mu):
    rec_mu, yard_mu = np.asarray(rec_mu, float), np.asarray(yard_mu, float)
    if not (np.isfinite(rec_mu).all() and np.isfinite(yard_mu).all()) or (rec_mu <= 0).any() or (yard_mu <= 0).any():
        raise ValueError('means must be finite and positive')
    u = nbinom.cdf(2, n=1/.15, p=1/(1+.15*rec_mu))
    v = gamma.cdf(39.5, a=1/.64**2, scale=yard_mu*.64**2)
    product = u*v
    denominator = u+v-product
    candidate = np.divide(product, denominator, out=np.zeros_like(product), where=denominator > 0)
    return u, v, product, candidate


def calculate(x, draws=5000):
    idx, ids = pd.factorize(x.game_id, sort=True)
    n = len(ids)
    if n < 2:
        raise ValueError('at least two games required')
    weights = np.random.default_rng(27777).multinomial(n, np.full(n, 1/n), size=draws)
    den = weights @ np.bincount(idx, minlength=n)
    u, v, base, candidate = probabilities(x.rec_mu, x.yard_mu)
    first = (x.receptions.to_numpy() <= 2).astype(float)
    second = (x.receiving_yards.to_numpy() < 40).astype(float)
    y = first * second
    metrics, ps = [], []
    for name in ('brier', 'log_loss'):
        if name == 'brier':
            a, b = (base-y)**2, (candidate-y)**2
        else:
            p, q = np.clip(base, .001, .999), np.clip(candidate, .001, .999)
            a, b = -(y*np.log(p)+(1-y)*np.log1p(-p)), -(y*np.log(q)+(1-y)*np.log1p(-q))
        diff = b-a
        point = float(diff.mean())
        boot = (weights @ np.bincount(idx, weights=diff, minlength=n)) / den
        pvalue = (1+np.count_nonzero(np.abs(boot-point) >= abs(point))) / (draws+1)
        ps.append(pvalue)
        metrics.append({'metric': name, 'baseline': float(a.mean()), 'candidate': float(b.mean()),
                        'difference': point, 'game_ci_95': np.quantile(boot, [.025,.975]).tolist()})
    for row, p in zip(metrics, prior.holm(ps)):
        row['holm_p'] = float(p)
    band = (candidate >= .70) & (candidate <= .90)
    return {'metrics': metrics, 'joint_hits': int(y.sum()), 'joint_rate': float(y.mean()),
            'baseline_mean': float(base.mean()), 'candidate_mean': float(candidate.mean()),
            'receptions_mean': float(u.mean()), 'receptions_rate': float(first.mean()),
            'yards_mean': float(v.mean()), 'yards_rate': float(second.mean()),
            'band_70_90': {'n': int(band.sum()), 'mean': float(candidate[band].mean()) if band.any() else None,
                           'rate': float(y[band].mean()) if band.any() else None}}


def main():
    entry = json.loads(LOOK.read_text())
    if entry.get('status') != 'PLANNED' or entry.get('look_index') != 2:
        raise RuntimeError('registered second look required')
    for path in (PREREG, LOOK):
        rel = str(path.relative_to(ROOT))
        subprocess.run(['git', 'cat-file', '-e', '9f7a72676:'+rel], cwd=ROOT, check=True)
        subprocess.run(['git', 'diff', '--quiet', '9f7a72676', '--', rel], cwd=ROOT, check=True)
    # Pin the reused preparation code to the original study's scored revision.
    expected = subprocess.check_output(['git', 'show', 'a28617d71:'+str(PREV.relative_to(ROOT))], cwd=ROOT)
    if PREV.read_bytes() != expected:
        raise RuntimeError('prior preparation code differs from its registered version')
    files = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    cols = ['player_id','game_id','season','week','season_type','position','receptions','receiving_yards']
    data = pd.concat([pd.read_csv(p, usecols=cols, low_memory=False) for p in files], ignore_index=True)
    x, counts = prior.prepare(data)
    if x.empty:
        raise ValueError('no eligible player-games')
    output = {'prereg_commit': '9f7a72676', 'source_sha256': hashes,
              'preparation_code_sha256': hashlib.sha256(expected).hexdigest(), 'counts': counts,
              'by_season': {str(k): int(v) for k,v in x.groupby('season').size().items()}, **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(output, indent=2)+'\n')
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()

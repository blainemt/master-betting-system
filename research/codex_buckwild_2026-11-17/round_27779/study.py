"""Preregistered, historical-only goalie-save calibration."""
from collections import Counter, defaultdict
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import warnings

import numpy as np
import scipy
import sklearn
from scipy.special import expit, logit
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'research/codex_manager/builds/2026-12-03_nhl_pricefree/games.json.gz'
ORIGINAL = ROOT / 'research/codex_buckwild_2026-11-17/round_27778/study.py'
REV = '2278cbf4b'


def verify_registration():
    for file in (OUT / 'PREREG.md', ROOT / 'research/codex_manager/look_ledger/NHL_R27779_GOALIE_CALIBRATION_LOOK.jsonl'):
        tracked = subprocess.check_output(['git', 'show', f'{REV}:{file.relative_to(ROOT)}'], cwd=ROOT)
        if file.read_bytes() != tracked:
            raise RuntimeError(f'Uncommitted or changed registration: {file}')
    old = subprocess.check_output(['git', 'show', f'7bc7a3c22:{ORIGINAL.relative_to(ROOT)}'], cwd=ROOT)
    if ORIGINAL.read_bytes() != old:
        raise RuntimeError('R27778 preparation code differs from scored revision')


def original_module():
    spec = spec_from_file_location('r27778_frozen', ORIGINAL)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fit_calibration(raw, y):
    raw = np.asarray(raw, dtype=float)
    y = np.asarray(y, dtype=int)
    if len(y) < 500 or len(np.unique(y)) != 2:
        raise ValueError('Training must contain at least 500 observations and both classes')
    x = logit(np.clip(raw, .001, .999)).reshape(-1, 1)
    model = LogisticRegression(C=1.0, penalty='l2', solver='lbfgs', max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter('error', ConvergenceWarning)
        warnings.filterwarnings('ignore', category=FutureWarning)
        model.fit(x, y)
    return float(model.intercept_[0]), float(model.coef_[0, 0])


def walk_forward(rows, probfn):
    bydate = defaultdict(list)
    for r in rows:
        bydate[r['date']].append(r)
    history = []
    out = []
    for day in sorted(bydate):
        today = bydate[day]
        scored_today = [r for r in today if r['season'] == 2024]
        if scored_today:
            mu_train = [r['mu'] for r in history]
            mu_test = [r['mu'] for r in scored_today]
            rec = [{**r, 'forecasts': {}} for r in scored_today]
            for threshold in (25, 30):
                _, train_raw = probfn(mu_train, threshold)
                _, test_raw = probfn(mu_test, threshold)
                y = [int(r['saves'] >= threshold) for r in history]
                a, b = fit_calibration(train_raw, y)
                pred = expit(a + b * logit(np.clip(test_raw, .001, .999)))
                for r, raw, p in zip(rec, test_raw, pred):
                    r['forecasts'][threshold] = (float(raw), float(p))
            out.extend(rec)
        history.extend(today)
    return out


def analyze(rows, holm):
    if not rows:
        raise ValueError('No evaluation observations')
    ids = sorted({r['game'] for r in rows})
    ind = {g:i for i,g in enumerate(ids)}
    group = np.array([ind[r['game']] for r in rows])
    n = len(ids)
    weights = np.random.default_rng(27779).multinomial(n, np.full(n, 1/n), size=5000)
    denominator = weights @ np.bincount(group, minlength=n)
    metrics, calibration = {}, {}
    for threshold in (25, 30):
        base, cand = np.array([r['forecasts'][threshold] for r in rows]).T
        y = np.array([int(r['saves'] >= threshold) for r in rows])
        band = (cand >= .7) & (cand <= .9)
        calibration[str(threshold)] = {'hits':int(y.sum()), 'mean_baseline':float(base.mean()),
            'mean_candidate':float(cand.mean()), 'hit_rate':float(y.mean()),
            'band_70_90': {'n':int(band.sum()),
                'mean_candidate':float(cand[band].mean()) if band.any() else None,
                'hit_rate':float(y[band].mean()) if band.any() else None}}
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                lb, lc = (base-y)**2, (cand-y)**2
            else:
                b, c = np.clip(base,.001,.999), np.clip(cand,.001,.999)
                lb, lc = -y*np.log(b)-(1-y)*np.log1p(-b), -y*np.log(c)-(1-y)*np.log1p(-c)
            diff = lc-lb
            obs = float(diff.mean())
            boot = (weights @ np.bincount(group,weights=diff,minlength=n))/denominator
            p = (1 + np.count_nonzero(np.abs(boot-obs) >= abs(obs)))/(len(boot)+1)
            metrics[f'{threshold}_{metric}'] = {'baseline':float(lb.mean()), 'candidate':float(lc.mean()),
                'difference':obs,'ci95':np.quantile(boot,[.025,.975]).tolist(),'p':float(p)}
    for metric, p in zip(metrics.values(), holm([m['p'] for m in metrics.values()])):
        metric['holm_p'] = float(p)
        del metric['p']
    return {'n_starts':len(rows), 'n_games':n, 'n_goalies':len({r['goalie'] for r in rows}),
        'date_min':min(r['date'] for r in rows), 'date_max':max(r['date'] for r in rows),
        'metrics':metrics, 'calibration':calibration}


def main():
    verify_registration()
    module = original_module()
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    with gzip.open(SOURCE,'rt') as fh:
        games = json.load(fh)
    rows, counts = module.prepare(games)
    predictions = walk_forward(rows,module.probabilities)
    result = analyze(predictions,module.holm)
    result.update({'preparation_counts':counts,'source_sha256':digest,
        'source_path':str(SOURCE.relative_to(ROOT)),'registration_commit':REV,
        'versions':{'numpy':np.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__}})
    (OUT / 'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

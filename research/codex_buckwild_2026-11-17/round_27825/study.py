"""Single registered historical look; paper research only."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'MLB_R27825_STARTER_ER_CAL_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27825_STARTER_ER_CAL_SCORED.jsonl'
SPEC = importlib.util.spec_from_file_location('prior_study', ROOT / 'research/codex_buckwild_2026-11-17/round_27824/study.py')
prior = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prior)


def predict_by_month(z, threshold):
    z = z.copy()
    mu = z.mu.to_numpy(float)
    z['base'] = nbinom.sf(threshold - 1, 1/.15, 1/(1+.15*mu))
    z['y'] = (z.earnedRuns >= threshold).astype(int)
    z['month'] = z.date.dt.strftime('%Y-%m')
    z['x'] = logit(np.clip(z.base, .001, .999))
    eval_months = sorted(z.loc[z.season.isin([2024, 2025]), 'month'].unique())
    out, folds = [], []
    for month in eval_months:
        start = pd.Timestamp(month + '-01', tz='UTC')
        train = z.loc[(z.date >= pd.Timestamp('2023-01-01', tz='UTC')) & (z.date < start)]
        test = z.loc[(z.month == month) & z.season.isin([2024, 2025])].copy()
        if len(train) < 100 or train.y.nunique() != 2 or test.empty:
            raise ValueError('insufficient training or empty test fold')
        model = LogisticRegression(C=1, solver='lbfgs', max_iter=1000).fit(train[['x']], train.y)
        test['candidate'] = model.predict_proba(test[['x']])[:, 1]
        folds.append({'month':month, 'n_train':len(train), 'n_test':len(test),
                      'train_latest':train.date.max().isoformat(),
                      'intercept':float(model.intercept_[0]), 'slope':float(model.coef_[0,0])})
        out.append(test)
    if not out:
        raise ValueError('no evaluation months')
    return pd.concat(out), folds


def holm(pvalues):
    p = np.asarray(pvalues, float)
    order = np.argsort(p)
    adjusted = np.empty(len(p))
    adjusted[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return adjusted


def summarize(z):
    out, scores, pvalues, event_rows = {}, [], [], []
    groups = np.sort(z.loc[z.season.isin([2024, 2025]), "game_pk"].unique())
    rng = np.random.default_rng(27825)
    weights = rng.multinomial(len(groups), np.full(len(groups), 1/len(groups)), size=5000)
    for threshold in (2, 4):
        pred, folds = predict_by_month(z, threshold)
        out[str(threshold)] = folds
        codes = pd.Categorical(pred.game_pk, categories=groups).codes
        if (codes < 0).any():
            raise ValueError('missing cluster')
        y, base, candidate = (pred[c].to_numpy(float) for c in ('y', 'base', 'candidate'))
        band = (candidate >= .70) & (candidate <= .90)
        event_rows.append({'threshold':threshold, 'n':len(pred), 'baseline_mean':float(base.mean()),
                           'candidate_mean':float(candidate.mean()), 'hit_rate':float(y.mean()),
                           'band_n':int(band.sum()), 'band_mean':float(candidate[band].mean()) if band.any() else None,
                           'band_hit':float(y[band].mean()) if band.any() else None})
        den = weights @ np.bincount(codes, minlength=len(groups))
        if (den == 0).any():
            raise ValueError('empty bootstrap draw')
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                a, b = (base-y)**2, (candidate-y)**2
            else:
                ba, cb = np.clip(base,.001,.999), np.clip(candidate,.001,.999)
                a = -y*np.log(ba)-(1-y)*np.log1p(-ba)
                b = -y*np.log(cb)-(1-y)*np.log1p(-cb)
            d = b-a
            boot = (weights @ np.bincount(codes, weights=d, minlength=len(groups))) / den
            point = float(d.mean())
            centered = boot-point
            p = float((1+np.sum(np.abs(centered) >= abs(point)))/(len(boot)+1))
            pvalues.append(p)
            scores.append({'threshold':threshold, 'metric':metric, 'baseline':float(a.mean()),
                           'candidate':float(b.mean()), 'difference':point,
                           'ci95':np.quantile(boot,[.025,.975]).tolist()})
    for s, p in zip(scores, holm(pvalues)):
        s['holm_p'] = float(p)
    return {'scores':scores, 'events':event_rows, 'folds':out}


def run():
    if (HERE/'results.json').exists() or SCORED.exists():
        raise RuntimeError('already scored; refusing repeat')
    subprocess.run(['git','cat-file','-e','6d623f5cf^{commit}'], cwd=ROOT, check=True)
    subprocess.run(['git','diff','--quiet','6d623f5cf','--',str((HERE/'PREREG.md').relative_to(ROOT)),str(LOOK.relative_to(ROOT))], cwd=ROOT, check=True)
    prior_results = json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_27824/results.json').read_text())
    paths = [ROOT/f'research/mlb_specialist/data/{kind}/{y}.parquet' for kind in ('games','box_pit') for y in range(2022,2026)]
    hashes = prior.hashes(paths)
    if hashes != prior_results['source_sha256']:
        raise ValueError('source hashes differ from prior study')
    games = pd.concat([pd.read_parquet(p) for p in paths[:4]], ignore_index=True)
    pitchers = pd.concat([pd.read_parquet(p) for p in paths[4:]], ignore_index=True)
    z, counts = prior.prepare(games, pitchers)
    ev = z[z.season.isin([2024,2025])]
    if len(ev) != 8856 or ev.game_pk.nunique() != 4807:
        raise ValueError('evaluation identity count mismatch')
    result = summarize(z)
    if hashes != prior.hashes(paths):
        raise ValueError('source changed during study')
    result.update({'n_starts':len(ev),'n_games':int(ev.game_pk.nunique()),'counts':counts,
                   'source_sha256':hashes,'prereg_commit':'6d623f5cf'})
    (HERE/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'scores':result['scores'], 'events':result['events'], 'fold_counts':{k:len(v) for k,v in result['folds'].items()}}, indent=2))

if __name__ == '__main__':
    run()

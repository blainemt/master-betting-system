"""One registered, paper-only opposing-team fumble joint comparison."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
PLAN = LEDGER / 'NFL_R27805_OPPOSING_FUMBLES_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27805_OPPOSING_FUMBLES_SCORED.jsonl'
COMMIT = '9f2ca4f73'
PRIOR = ROOT / 'research/codex_buckwild_2026-11-17/round_27804'
spec = importlib.util.spec_from_file_location('round27804', PRIOR / 'study.py')
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def pair_games(x):
    pairs = []
    rejected = 0
    for game, rows in x.groupby('game_id', sort=True):
        if len(rows) != 2:
            rejected += 1
            continue
        a, b = [r for _, r in rows.sort_values('team').iterrows()]
        if (a.team == b.team or a.opponent != b.team or b.opponent != a.team
                or a.season != b.season or a.week != b.week):
            rejected += 1
            continue
        pairs.append({'game': game, 'season': int(a.season), 'week': int(a.week),
                      'mu_a': float(a.mu), 'mu_b': float(b.mu),
                      'hit_a': int(a.fumbles >= 1), 'hit_b': int(b.fumbles >= 1)})
    return pd.DataFrame(pairs), rejected


def probabilities(mu_a, mu_b):
    a, b = np.asarray(mu_a, float), np.asarray(mu_b, float)
    if not np.isfinite(a).all() or not np.isfinite(b).all() or (a < 0).any() or (b < 0).any():
        raise ValueError('invalid prior mean')
    p = nbinom.sf(0, 2, 2/(2+a))
    q = nbinom.sf(0, 2, 2/(2+b))
    base = p*q
    candidate = base*(1+.5*(1-p)*(1-q))
    return p, q, base, candidate


def holm(values):
    values = np.asarray(values, float)
    adjusted = np.zeros(len(values)); current = 0.
    for rank, index in enumerate(np.argsort(values)):
        current = max(current, min(1., (len(values)-rank)*values[index]))
        adjusted[index] = current
    return adjusted


def analyze(x):
    if len(x) < 2 or x.game.duplicated().any():
        raise ValueError('need at least two unique games')
    p, q, a, b = probabilities(x.mu_a, x.mu_b)
    y1, y2 = x.hit_a.to_numpy(), x.hit_b.to_numpy()
    y = y1*y2
    rng = np.random.default_rng(27805)
    # Each row is a game; bootstrap entire games.
    idx = rng.integers(0, len(x), size=(5000, len(x)))
    comparisons, pvalues = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            la, lb = (a-y)**2, (b-y)**2
        else:
            aa, bb = np.clip(a, .001, .999), np.clip(b, .001, .999)
            la = -(y*np.log(aa)+(1-y)*np.log1p(-aa))
            lb = -(y*np.log(bb)+(1-y)*np.log1p(-bb))
        d = lb-la
        point = float(d.mean())
        boot = d[idx].mean(axis=1)
        pvalue = (1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/5001
        pvalues.append(pvalue)
        comparisons.append({'metric':metric, 'baseline':float(la.mean()), 'candidate':float(lb.mean()),
                            'difference':point, 'ci95':np.quantile(boot,[.025,.975]).tolist()})
    for row, adj in zip(comparisons, holm(pvalues)):
        row['holm_p'] = float(adj)
    band = (b >= .70) & (b <= .90)
    return {'n_games':len(x), 'seasons':{str(k):int(v) for k,v in x.season.value_counts().sort_index().items()},
            'marginal':{'mean_forecast':float(np.concatenate([p,q]).mean()),
                        'hit_rate':float(np.concatenate([y1,y2]).mean())},
            'joint':{'baseline_mean':float(a.mean()),'candidate_mean':float(b.mean()),
                     'hits':int(y.sum()),'hit_rate':float(y.mean())},
            'band_70_90':{'n':int(band.sum()),'mean_p':float(b[band].mean()) if band.any() else None,
                          'hit_rate':float(y[band].mean()) if band.any() else None},
            'comparisons':comparisons}


def main():
    if SCORED.exists() or (HERE/'results.json').exists():
        raise RuntimeError('already scored')
    for path in (PLAN, HERE/'PREREG.md'):
        rel = path.relative_to(ROOT).as_posix()
        if subprocess.check_output(['git','show',f'{COMMIT}:{rel}'],cwd=ROOT) != path.read_bytes():
            raise RuntimeError('committed registration mismatch')
    # The previous round's parser is part of the preregistered method.
    rel = (PRIOR/'study.py').relative_to(ROOT).as_posix()
    if subprocess.check_output(['git','show',f'a51a0a407:{rel}'],cwd=ROOT) != (PRIOR/'study.py').read_bytes():
        raise RuntimeError('previous preparation code changed')
    plan = json.loads(PLAN.read_text())
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: row = json.loads(line)
            except json.JSONDecodeError: continue
            if row.get('family_id') == plan['family_id']:
                raise RuntimeError('joint family already scored')
            if (row.get('sample_id') == plan['sample_id'] and row.get('round') != 27804):
                raise RuntimeError('unexpected scored look on fumble sample')
    old = json.loads((PRIOR/'results.json').read_text())
    paths = [ROOT/f'data/raw/nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes = {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    if hashes != old['input_sha256']:
        raise RuntimeError('historical source hashes changed')
    data = pd.concat([pd.read_csv(p,usecols=previous.COLS,low_memory=False) for p in paths],ignore_index=True)
    x, exclusions = previous.prepare(data)
    if len(x) != old['n_team_games'] or x.game_id.nunique() != old['n_games']:
        raise RuntimeError('team-game sample mismatch')
    games, rejected = pair_games(x)
    if games.empty: raise RuntimeError('no valid paired games')
    res = analyze(games)
    res.update(prereg_commit=COMMIT, input_sha256=hashes, source_team_games=len(x),
               rejected_unpaired_or_inconsistent_games=rejected, exclusions=exclusions)
    with (HERE/'results.json').open('x') as f:
        json.dump(res,f,indent=2,allow_nan=False); f.write('\n')
    record = {'record_type':'scored_look','status':'SCORED','round':27805,
              'family_id':plan['family_id'],'family_look_index':1,'sample_id':plan['sample_id'],
              'conservative_overlapping_team_game_look_index':3,'sample_status':'CLOSED',
              'prior_overlapping_rounds':[27774,27804],'prereg_commit':COMMIT,'n_games':len(games),
              'holm_p':[r['holm_p'] for r in res['comparisons']],
              'results':'research/codex_buckwild_2026-11-17/round_27805/results.json',
              'report':'research/codex_buckwild_2026-11-17/round_27805/REPORT.md',
              'note':'Exposed historical joint; no market pricing or promotion.'}
    with SCORED.open('x') as f:
        f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(res,indent=2))

if __name__ == '__main__': main()

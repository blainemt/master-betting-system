"""Single registered, paper-only opposite-side probability comparison."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27866_REC_NO_YARDS_YES_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27866_REC_NO_YARDS_YES_SCORED.jsonl'
PREVIOUS = ROOT / 'research/codex_buckwild_2026-11-17/round_27777/study.py'
spec = importlib.util.spec_from_file_location('lower_tail', PREVIOUS)
lower_tail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lower_tail)


def probabilities(rec_mu, yard_mu):
    u, v, _, c = lower_tail.probabilities(rec_mu, yard_mu)
    return u, 1-v, u*(1-v), u-c


def calculate(x, draws=5000):
    idx, ids = pd.factorize(x.game_id, sort=True)
    n = len(ids)
    if n < 2 or len(x) == 0:
        raise ValueError('at least two games required')
    weights = np.random.default_rng(27866).multinomial(n, np.full(n, 1/n), size=draws)
    den = weights @ np.bincount(idx, minlength=n)
    u, q, base, candidate = probabilities(x.rec_mu, x.yard_mu)
    if np.any(candidate < -1e-12) or np.any(candidate > np.minimum(u,q)+1e-12):
        raise ValueError('invalid joint probability')
    a = (x.receptions.to_numpy() <= 2).astype(float)
    b = (x.receiving_yards.to_numpy() >= 40).astype(float)
    y = a*b
    if len(np.unique(y)) != 2:
        raise ValueError('both joint outcome classes required')
    metrics, ps = [], []
    for name in ('brier','log_loss'):
        if name == 'brier':
            la, lb = (base-y)**2, (candidate-y)**2
        else:
            pa, pb = np.clip(base,.001,.999), np.clip(candidate,.001,.999)
            la = -(y*np.log(pa)+(1-y)*np.log1p(-pa))
            lb = -(y*np.log(pb)+(1-y)*np.log1p(-pb))
        difference = lb-la
        mean = float(difference.mean())
        boot = (weights @ np.bincount(idx, weights=difference, minlength=n))/den
        p = (1+np.count_nonzero(np.abs(boot-mean)>=abs(mean)))/(draws+1)
        ps.append(p)
        metrics.append({'metric':name,'baseline':float(la.mean()),'candidate':float(lb.mean()),
                        'difference':mean,'game_ci_95':np.quantile(boot,[.025,.975]).tolist()})
    for row, p in zip(metrics,lower_tail.prior.holm(ps)):
        row['holm_p'] = float(p)
    band=(candidate>=.70)&(candidate<=.90)
    return {'metrics':metrics,'joint_hits':int(y.sum()),'joint_rate':float(y.mean()),
            'baseline_mean':float(base.mean()),'candidate_mean':float(candidate.mean()),
            'reception_under_mean':float(u.mean()),'reception_under_rate':float(a.mean()),
            'yard_over_mean':float(q.mean()),'yard_over_rate':float(b.mean()),
            'band_70_90':{'n':int(band.sum()),'mean':float(candidate[band].mean()) if band.any() else None,
                          'rate':float(y[band].mean()) if band.any() else None}}


def main():
    if (OUT/'results.json').exists() or SCORED.exists():
        raise RuntimeError('look already scored; do not rerun')
    entry = json.loads(LOOK.read_text())
    if entry['status'] != 'PLANNED' or entry['look_index'] != 3:
        raise RuntimeError('missing third-look registration')
    for name, index in [('NFL_R27767_REC_YARDS_COPULA_SCORED.jsonl',1),('NFL_R27777_REC_YARDS_LOWER_SCORED.jsonl',2)]:
        previous=json.loads((LEDGER/name).read_text())
        if previous['status'] != 'SCORED' or previous['look_index'] != index or previous['family_id'] != entry['family_id'] or previous['sample_id'] != entry['sample_id']:
            raise RuntimeError('inconsistent prior look')
    for path in (OUT/'PREREG.md', LOOK):
        rel=str(path.relative_to(ROOT))
        subprocess.run(['git','cat-file','-e','49595c46c:'+rel],cwd=ROOT,check=True)
        subprocess.run(['git','diff','--quiet','49595c46c','--',rel],cwd=ROOT,check=True)
    for path,commit in ((PREVIOUS,'9f7a72676'),(lower_tail.PREV,'a28617d71')):
        # The previous scorer was committed with the score, after its prereg.
        if path == PREVIOUS:
            commit='HEAD'
        rel=str(path.relative_to(ROOT))
        expected=subprocess.check_output(['git','show',commit+':'+rel],cwd=ROOT)
        if path.read_bytes()!=expected:
            raise RuntimeError('changed preparation code')
    files=[ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    old=json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_27777/results.json').read_text())
    if hashes != old['source_sha256']:
        raise RuntimeError('source hashes differ from prior same-sample study')
    cols=['player_id','game_id','season','week','season_type','position','receptions','receiving_yards']
    data=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x, counts=lower_tail.prior.prepare(data)
    result={'prereg_commit':'49595c46c','source_sha256':hashes,'counts':counts,
            'n_players':int(x.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()}, **calculate(x)}
    if hashes != {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}:
        raise RuntimeError('source changed during scoring')
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()

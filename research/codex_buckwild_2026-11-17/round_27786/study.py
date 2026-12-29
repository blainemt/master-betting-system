"""Registered historical NBA blocked-shot count comparison; paper research only."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'data/nba_factors/player_features.pkl'
PREREG = OUT / 'PREREG.md'
LOOK = ROOT / 'research/codex_manager/look_ledger/NBA_R27786_PLAYER_BLOCKS_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NBA_R27786_PLAYER_BLOCKS_SCORED.jsonl'
COMMIT = '4e29dba83'


def prepare(data):
    d = data[['gid','pid','date','season','dnp','min','blk']].copy()
    d['date'] = pd.to_datetime(d.date, errors='coerce', utc=True).dt.normalize()
    for k in ('season','dnp','min','blk'):
        d[k] = pd.to_numeric(d[k], errors='coerce')
    valid = (d.season.isin([2023,2024,2025]) & d.dnp.eq(0) &
             d[['gid','pid','date']].notna().all(axis=1) & np.isfinite(d['min']) &
             (d['min'] > 0) & np.isfinite(d.blk) & (d.blk >= 0) & (d.blk % 1 == 0))
    x = d.loc[valid].copy()
    counts = {'input_rows':len(d), 'invalid_or_other_rows':int((~valid).sum())}
    for keys, name in [(['pid','gid'],'duplicate_player_game_rows_removed'),
                       (['pid','date'],'duplicate_player_date_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[name] = n - len(x)
    x = x.sort_values(['pid','date','gid'], kind='stable')
    x['mu'] = x.groupby('pid', sort=False).blk.transform(lambda s: s.shift().rolling(10,min_periods=7).mean())
    n = len(x)
    x = x.loc[x.season.isin([2024,2025]) & x.mu.notna()].copy()
    counts['not_evaluation_or_insufficient_history'] = n-len(x)
    return x, counts


def probabilities(mu, threshold):
    mu = np.asarray(mu, dtype=float)
    if np.any(~np.isfinite(mu)) or np.any(mu < 0) or threshold < 1:
        raise ValueError('invalid mean or threshold')
    shape = 1/.15
    return poisson.sf(threshold-1, mu), nbinom.sf(threshold-1, shape, shape/(shape+mu))


def holm(ps):
    a = np.asarray(ps); out = np.empty(len(a)); prev = 0.
    for rank, i in enumerate(np.argsort(a)):
        prev = max(prev, min(1., (len(a)-rank)*a[i])); out[i] = prev
    return out


def calculate(x, draws=5000):
    ids, games = pd.factorize(x.gid, sort=True)
    n = len(games)
    if n < 2: raise ValueError('at least two games required')
    weights = np.random.default_rng(27786).multinomial(n,np.full(n,1/n),size=draws)
    denom = weights @ np.bincount(ids,minlength=n)
    metrics, desc, ps = [], [], []
    for threshold in (1,2):
        y = (x.blk.to_numpy() >= threshold).astype(float)
        base, cand = probabilities(x.mu, threshold)
        band = (cand >= .70) & (cand <= .90)
        desc.append({'threshold':threshold,'baseline_mean':float(base.mean()),
                     'candidate_mean':float(cand.mean()),'hit_rate':float(y.mean()),
                     'candidate_70_90':{'n':int(band.sum()),
                       'mean':float(cand[band].mean()) if band.any() else None,
                       'hit_rate':float(y[band].mean()) if band.any() else None}})
        for metric in ('brier','log_loss'):
            if metric == 'brier':
                a,b = (base-y)**2,(cand-y)**2
            else:
                p,q = np.clip(base,.001,.999),np.clip(cand,.001,.999)
                a,b = -(y*np.log(p)+(1-y)*np.log1p(-p)),-(y*np.log(q)+(1-y)*np.log1p(-q))
            delta = b-a
            point = float(delta.mean())
            boot = (weights @ np.bincount(ids,weights=delta,minlength=n))/denom
            ps.append((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
            metrics.append({'threshold':threshold,'metric':metric,'baseline':float(a.mean()),
                            'candidate':float(b.mean()),'difference':point,
                            'game_ci_95':np.quantile(boot,[.025,.975]).tolist()})
    for row,p in zip(metrics,holm(ps)): row['holm_p']=float(p)
    return {'n':len(x),'games':n,'players':int(x.pid.nunique()),
            'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
            'descriptive':desc,'metrics':metrics}


def main():
    for path in (PREREG,LOOK):
        rel = str(path.relative_to(ROOT))
        subprocess.run(['git','cat-file','-e',COMMIT+':'+rel],cwd=ROOT,check=True)
        subprocess.run(['git','diff','--quiet',COMMIT,'--',rel],cwd=ROOT,check=True)
    look = json.loads(LOOK.read_text())
    if look['status'] != 'PLANNED' or look['sample_look_index'] != 3 or SCORED.exists():
        raise RuntimeError('look is unavailable or already scored')
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    x, counts = prepare(pd.read_pickle(SOURCE))
    result = {'prereg_commit':COMMIT,'source':str(SOURCE.relative_to(ROOT)),
              'source_sha256':digest,'preparation':counts,**calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__': main()

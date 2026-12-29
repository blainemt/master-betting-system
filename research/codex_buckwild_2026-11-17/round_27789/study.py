"""Preregistered, appearance-conditional college joint model; historical paper only."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LOOK = ROOT / 'research/codex_manager/look_ledger/NCAAB_R27789_JOINT_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NCAAB_R27789_JOINT_SCORED.jsonl'
PREREG = OUT / 'PREREG.md'
COLUMNS = ['game_id','season','season_type','game_date','athlete_id','minutes','did_not_play','assists','rebounds']


def prepare(data):
    d = data[COLUMNS].copy()
    d['game_date'] = pd.to_datetime(d.game_date, errors='coerce')
    for k in ('game_id','season','season_type','athlete_id','minutes','assists','rebounds'):
        d[k] = pd.to_numeric(d[k], errors='coerce')
    valid = (d.season.isin([2023, 2024, 2025, 2026]) & d.season_type.eq(2)
        & d[['game_id','athlete_id','game_date']].notna().all(axis=1)
        & np.isfinite(d.game_id) & np.isfinite(d.athlete_id) & (d.game_id > 0) & (d.athlete_id > 0)
        & np.isfinite(d.minutes) & (d.minutes > 0) & d.did_not_play.eq(False))
    for k in ('assists','rebounds'):
        valid &= np.isfinite(d[k]) & (d[k] >= 0) & (d[k] % 1 == 0)
    x = d.loc[valid].copy()
    counts = {'input_rows': len(d), 'invalid_rows': int((~valid).sum())}
    for keys, name in [(['athlete_id','game_id'],'duplicate_player_game_rows_removed'),
                       (['athlete_id','game_date'],'duplicate_player_date_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[name] = n-len(x)
    x = x.sort_values(['athlete_id','game_date','game_id'], kind='stable')
    x['assist_event'] = (x.assists >= 3).astype(float)
    x['rebound_event'] = (x.rebounds >= 6).astype(float)
    for event, out in [('assist_event','p'), ('rebound_event','q')]:
        grouped = x.groupby('athlete_id', sort=False)[event]
        x[out] = grouped.transform(lambda s: (s.shift().rolling(10,min_periods=7).sum()+1) /
                                             (s.shift().rolling(10,min_periods=7).count()+2))
    n = len(x)
    x = x.loc[x.season.isin([2025, 2026]) & x.p.notna() & x.q.notna()].copy()
    counts['training_or_insufficient_history'] = n-len(x)
    return x, counts


def probabilities(p, q):
    p, q = np.asarray(p,dtype=float), np.asarray(q,dtype=float)
    if np.any(~np.isfinite(p)) or np.any(~np.isfinite(q)) or np.any((p<0)|(p>1)) or np.any((q<0)|(q>1)):
        raise ValueError('invalid marginal probability')
    base = p*q
    return base, base*(1+0.5*(1-p)*(1-q))


def holm(values):
    a=np.asarray(values); out=np.empty(len(a)); last=0.
    for rank, i in enumerate(np.argsort(a)):
        last=max(last,min(1.,(len(a)-rank)*a[i]));out[i]=last
    return out


def calculate(x, draws=5000):
    ids, games = pd.factorize(x.game_id,sort=True); n=len(games)
    if n<2: raise ValueError('at least two games required')
    group_n=np.bincount(ids,minlength=n)
    y=(x.assist_event.to_numpy()*x.rebound_event.to_numpy()).astype(float)
    base,cand=probabilities(x.p,x.q)
    metrics=[]; sums=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': a,b=(base-y)**2,(cand-y)**2
        else:
            p,q=np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a,b=-(y*np.log(p)+(1-y)*np.log1p(-p)),-(y*np.log(q)+(1-y)*np.log1p(-q))
        delta=b-a
        metrics.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':float(delta.mean())})
        sums.append(np.bincount(ids,weights=delta,minlength=n))
    sums=np.array(sums).T
    rng=np.random.default_rng(27789); res=[]
    for start in range(0,draws,32):
        weights=rng.multinomial(n,np.full(n,1/n),size=min(32,draws-start))
        res.append((weights@sums)/(weights@group_n)[:,None])
    boot=np.vstack(res); pvalues=[]
    for i,row in enumerate(metrics):
        row['game_ci_95']=np.quantile(boot[:,i],[.025,.975]).tolist()
        pvalues.append((1+np.count_nonzero(np.abs(boot[:,i]-row['difference']) >= abs(row['difference'])))/(draws+1))
    for row,v in zip(metrics,holm(pvalues)):row['holm_p']=float(v)
    band=(cand>=.7)&(cand<=.9)
    return {'n':len(x),'games':n,'players':int(x.athlete_id.nunique()),
        'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
        'mean_assist_p':float(x.p.mean()),'assist_rate':float(x.assist_event.mean()),
        'mean_rebound_p':float(x.q.mean()),'rebound_rate':float(x.rebound_event.mean()),
        'mean_baseline_joint_p':float(base.mean()),'mean_candidate_joint_p':float(cand.mean()),'joint_rate':float(y.mean()),
        'candidate_70_90':{'n':int(band.sum()),'mean':float(cand[band].mean()) if band.any() else None,
                           'hit_rate':float(y[band].mean()) if band.any() else None}, 'metrics':metrics}


def main():
    for path in (PREREG, LOOK):
        rel=str(path.relative_to(ROOT))
        subprocess.run(['git','cat-file','-e','HEAD:'+rel],cwd=ROOT,check=True)
        subprocess.run(['git','diff','--quiet','HEAD','--',rel],cwd=ROOT,check=True)
    if SCORED.exists() or json.loads(LOOK.read_text())['status'] != 'PLANNED': raise RuntimeError('look unavailable')
    frames=[]; hashes={}
    for year in (2023,2024,2025,2026):
        path=ROOT/f'data/cbb/player_box_{year}.parquet'
        hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
        frames.append(pd.read_parquet(path,columns=COLUMNS))
    x,counts=prepare(pd.concat(frames,ignore_index=True))
    result=calculate(x); result.update({'source_sha256':hashes,'exclusions':counts})
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()

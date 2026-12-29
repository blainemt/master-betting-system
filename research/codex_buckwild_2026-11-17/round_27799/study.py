"""Registered paper-only comparison of pregame punt-inside-20 forecasts."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PREREG = 'research/codex_buckwild_2026-11-17/round_27799/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NFL_R27799_INSIDE20_LOOK.jsonl'
COMMIT = '6673d232e'
COLUMNS = ['player_id','game_id','season','week','season_type','position','pt_att','pt_inside_20']


def prepare(d):
    d = d[COLUMNS].copy()
    for c in ('season','week','pt_att','pt_inside_20'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    valid = (d.season_type.eq('REG') & d.position.eq('P') & d.player_id.notna() & d.game_id.notna()
             & d.season.isin(range(2020,2026)) & d.week.between(1,18))
    for c in ('season','week','pt_att','pt_inside_20'):
        valid &= np.isfinite(d[c]) & d[c].ge(0) & d[c].eq(np.floor(d[c]))
    valid &= d.pt_inside_20.le(d.pt_att)
    x=d.loc[valid].copy()
    counts={'input_rows':len(d),'invalid_or_other_rows':int((~valid).sum())}
    for cols,label in [(['player_id','game_id'],'duplicate_player_game_rows_removed'),
                       (['player_id','season','week'],'duplicate_player_week_rows_removed')]:
        before=len(x); x=x.loc[~x.duplicated(cols,keep=False)].copy();counts[label]=before-len(x)
    x=x.sort_values(['player_id','season','week'],kind='stable')
    group=x.groupby('player_id',sort=False)
    x['prior_att']=group.pt_att.transform(lambda s:s.shift().rolling(8,min_periods=5).sum())
    x['prior_in']=group.pt_inside_20.transform(lambda s:s.shift().rolling(8,min_periods=5).sum())
    x['prior_n']=group.pt_att.transform(lambda s:s.shift().rolling(8,min_periods=5).count())
    before=len(x)
    x=x.loc[x.season.isin([2024,2025]) & x.prior_att.notna() & x.prior_in.notna()].copy()
    counts['history_or_insufficient_rows']=before-len(x)
    return x,counts


def probabilities(x):
    mu=x.prior_att.to_numpy()/x.prior_n.to_numpy()
    rate=(x.prior_in.to_numpy()+3.5)/(x.prior_att.to_numpy()+10)
    return -np.expm1(-mu*.35), -np.expm1(-mu*rate)


def calculate(x,draws=5000):
    if x.empty: raise ValueError('No eligible rows')
    base,cand=probabilities(x); y=x.pt_inside_20.ge(1).to_numpy().astype(float)
    if not (np.isfinite(base).all() and np.isfinite(cand).all()): raise ValueError('invalid predictions')
    ids,games=pd.factorize(x.game_id,sort=True); n=len(games)
    if n<2: raise ValueError('Not enough games')
    cluster_n=np.bincount(ids,minlength=n)
    rng=np.random.default_rng(27799)
    weights=rng.multinomial(n,np.full(n,1/n),size=draws)
    results=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': a=(base-y)**2;b=(cand-y)**2
        else:
            p,q=np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a=-(y*np.log(p)+(1-y)*np.log1p(-p));b=-(y*np.log(q)+(1-y)*np.log1p(-q))
        diff=b-a; delta=float(diff.mean())
        boot=(weights@np.bincount(ids,weights=diff,minlength=n))/(weights@cluster_n)
        pv=(1+np.count_nonzero(np.abs(boot-delta)>=abs(delta)))/(draws+1)
        results.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),
                        'difference':delta,'ci95':np.quantile(boot,[.025,.975]).tolist(),'p':float(pv)})
    order=np.argsort([v['p'] for v in results]);prev=0.
    for rank,idx in enumerate(order):
        prev=max(prev,min(1.,(len(results)-rank)*results[idx]['p']));results[idx]['holm_p']=prev
    for row in results: del row['p']
    band=(cand>=.70)&(cand<=.90)
    return {'n':len(x),'games':n,'players':int(x.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
            'outcome_rate':float(y.mean()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),
            'band_70_90':{'n':int(band.sum()),'mean_p':float(cand[band].mean()) if band.any() else None,
                          'hit_rate':float(y[band].mean()) if band.any() else None},'metrics':results}


def main():
    if (OUT/'results.json').exists() or (ROOT/'research/codex_manager/look_ledger/NFL_R27799_INSIDE20_SCORED.jsonl').exists():
        raise RuntimeError('Already scored; do not rerun')
    for path in (PREREG,LOOK):
        saved=subprocess.check_output(['git','show',f'{COMMIT}:{path}'],cwd=ROOT)
        if saved!=(ROOT/path).read_bytes(): raise RuntimeError(f'Preregistration mismatch: {path}')
    paths=[ROOT/f'data/raw/nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    data=pd.concat([pd.read_csv(p,usecols=COLUMNS,low_memory=False) for p in paths],ignore_index=True)
    x,counts=prepare(data); result=calculate(x)
    result.update({'exclusions':counts,'input_sha256':hashes,'prereg_commit':COMMIT,'bootstrap_draws':5000,'seed':27799})
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()

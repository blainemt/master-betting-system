"""Preregistered college assist distribution comparison; paper research only."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LOOK = ROOT / 'research/codex_manager/look_ledger/NCAAB_R27788_ASSISTS_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NCAAB_R27788_ASSISTS_SCORED.jsonl'
PREREG = OUT / 'PREREG.md'
COLUMNS = ['game_id','season','season_type','game_date','athlete_id','minutes','did_not_play','assists']


def prepare(data):
    d = data[COLUMNS].copy()
    d['game_date'] = pd.to_datetime(d.game_date,errors='coerce')
    for k in ('game_id','season','season_type','athlete_id','minutes','assists'):
        d[k] = pd.to_numeric(d[k],errors='coerce')
    valid = (d.season.isin([2023,2024,2025,2026]) & d.season_type.eq(2) & d[['game_id','athlete_id','game_date']].notna().all(axis=1)
        & np.isfinite(d.game_id) & np.isfinite(d.athlete_id) & (d.game_id > 0) & (d.athlete_id > 0)
        & np.isfinite(d.minutes) & (d.minutes > 0) & d.did_not_play.eq(False)
        & np.isfinite(d.assists) & (d.assists >= 0) & (d.assists % 1 == 0))
    x = d.loc[valid].copy()
    counts = {'input_rows':len(d),'invalid_rows':int((~valid).sum())}
    for keys,name in [(['athlete_id','game_id'],'duplicate_player_game_rows_removed'),
                      (['athlete_id','game_date'],'duplicate_player_date_rows_removed')]:
        n=len(x); x=x.loc[~x.duplicated(keys,keep=False)].copy(); counts[name]=n-len(x)
    x=x.sort_values(['athlete_id','game_date','game_id'],kind='stable')
    x['mu']=x.groupby('athlete_id',sort=False).assists.transform(lambda s:s.shift().rolling(10,min_periods=7).mean())
    n=len(x);x=x.loc[x.season.isin([2025,2026]) & x.mu.notna()].copy()
    counts['training_or_insufficient_history']=n-len(x)
    return x,counts


def probabilities(mu,k):
    mu=np.asarray(mu,dtype=float)
    if np.any(~np.isfinite(mu)) or np.any(mu<0) or k<1: raise ValueError('invalid inputs')
    return poisson.sf(k-1,mu),.85*poisson.sf(k-1,mu/.85)


def holm(p):
    a=np.asarray(p);out=np.empty(len(a));prev=0.
    for rank,i in enumerate(np.argsort(a)):
        prev=max(prev,min(1.,(len(a)-rank)*a[i]));out[i]=prev
    return out


def calculate(x,draws=5000):
    ids,games=pd.factorize(x.game_id,sort=True);n=len(games)
    if n<2: raise ValueError('at least two games required')
    group_n=np.bincount(ids,minlength=n); metrics=[]; summaries=[];sums=[]
    for threshold in (1,3):
        y=(x.assists.to_numpy()>=threshold).astype(float)
        base,cand=probabilities(x.mu,threshold)
        band=(cand>=.70)&(cand<=.90)
        summaries.append({'threshold':threshold,'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'hit_rate':float(y.mean()),'candidate_70_90':{'n':int(band.sum()),'mean':float(cand[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None}})
        for metric in ('brier','log_loss'):
            if metric=='brier': a,b=(base-y)**2,(cand-y)**2
            else:
                p,q=np.clip(base,.001,.999),np.clip(cand,.001,.999)
                a,b=-(y*np.log(p)+(1-y)*np.log1p(-p)),-(y*np.log(q)+(1-y)*np.log1p(-q))
            delta=b-a
            metrics.append({'threshold':threshold,'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':float(delta.mean())})
            sums.append(np.bincount(ids,weights=delta,minlength=n))
    sums=np.array(sums).T
    rng=np.random.default_rng(27788);res=[]
    for start in range(0,draws,32):
        weights=rng.multinomial(n,np.full(n,1/n),size=min(32,draws-start))
        res.append((weights@sums)/(weights@group_n)[:,None])
    boot=np.vstack(res); p=[]
    for i,row in enumerate(metrics):
        row['game_ci_95']=np.quantile(boot[:,i],[.025,.975]).tolist()
        p.append((1+np.count_nonzero(np.abs(boot[:,i]-row['difference'])>=abs(row['difference'])))/(draws+1))
    for row,v in zip(metrics,holm(p)): row['holm_p']=float(v)
    return {'n':len(x),'games':n,'players':int(x.athlete_id.nunique()),'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},'descriptive':summaries,'metrics':metrics}


def main():
    for path in (PREREG,LOOK):
        rel=str(path.relative_to(ROOT))
        subprocess.run(['git','cat-file','-e','HEAD:'+rel],cwd=ROOT,check=True)
        subprocess.run(['git','diff','--quiet','HEAD','--',rel],cwd=ROOT,check=True)
    if SCORED.exists() or json.loads(LOOK.read_text())['status']!='PLANNED': raise RuntimeError('look unavailable')
    frames=[];hashes={}
    for year in (2023,2024,2025,2026):
        p=ROOT/f'data/cbb/player_box_{year}.parquet'
        hashes[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
        frames.append(pd.read_parquet(p,columns=COLUMNS))
    x,counts=prepare(pd.concat(frames,ignore_index=True))
    result=calculate(x);result.update({'source_sha256':hashes,'exclusions':counts})
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()

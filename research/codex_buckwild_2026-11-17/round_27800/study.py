"""Fixed, pre-registered historical punt-return count comparison."""
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
import pandas as pd
from scipy.stats import poisson, nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
COLS = ['player_id','game_id','season','week','season_type','punt_returns']
PREREG = 'research/codex_buckwild_2026-11-17/round_27800/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NFL_R27800_PUNT_RETURN_AMEND_LOOK.jsonl'
SCORED = ROOT/'research/codex_manager/look_ledger/NFL_R27800_PUNT_RETURN_SCORED.jsonl'
COMMIT = '45ef93e07'

def prepare(d):
    d=d[COLS].copy()
    for c in ('season','week','punt_returns'): d[c]=pd.to_numeric(d[c],errors='coerce')
    valid=(d.season_type.eq('REG') & d.player_id.notna() & d.game_id.notna() & d.season.isin(range(2020,2024)) & d.week.between(1,18))
    for c in ('season','week','punt_returns'): valid &= np.isfinite(d[c]) & d[c].ge(0) & d[c].eq(np.floor(d[c]))
    x=d.loc[valid].copy(); counts={'input_rows':len(d),'invalid_or_missing':int((~valid).sum())}
    for cols, name in [(['player_id','game_id'],'duplicate_player_game'),(['player_id','season','week'],'duplicate_player_week')]:
        before=len(x); x=x.loc[~x.duplicated(cols,keep=False)].copy(); counts[name]=before-len(x)
    x=x.sort_values(['player_id','season','week'],kind='stable')
    x['mu']=x.groupby('player_id',sort=False).punt_returns.transform(lambda s:s.shift().rolling(8,min_periods=5).mean())
    before=len(x); x=x.loc[x.season.isin([2022,2023]) & x.mu.ge(.5)].copy(); counts['history_or_insufficient']=before-len(x)
    return x,counts

def probabilities(mu,k):
    mu=np.asarray(mu,dtype=float)
    return poisson.sf(k-1,mu),nbinom.sf(k-1,2,2/(2+mu))

def holm(p):
    order=np.argsort(p); a=np.empty(len(p)); last=0.
    for i,j in enumerate(order): last=max(last,min(1.,(len(p)-i)*p[j])); a[j]=last
    return a

def calculate(x,draws=5000):
    if x.empty: raise ValueError('No eligible observations; do not retune')
    diffs=[]; scores=[]; cal=[]
    for k in (2,3):
        b,c=probabilities(x.mu,k); y=(x.punt_returns.to_numpy()>=k).astype(float)
        for metric in ('brier','log_loss'):
            if metric=='brier': lb=(b-y)**2; lc=(c-y)**2
            else:
                b1=np.clip(b,.001,.999); c1=np.clip(c,.001,.999)
                lb=-(y*np.log(b1)+(1-y)*np.log1p(-b1)); lc=-(y*np.log(c1)+(1-y)*np.log1p(-c1))
            diffs.append(lc-lb); scores.append({'threshold':k,'metric':metric,'baseline':float(lb.mean()),'candidate':float(lc.mean())})
        m=(c>=.7)&(c<=.9)
        cal.append({'threshold':k,'n':int(m.sum()),'mean_p':float(c[m].mean()) if m.any() else None,'hit_rate':float(y[m].mean()) if m.any() else None,'overall_p':float(c.mean()),'overall_hit':float(y.mean())})
    codes,ids=pd.factorize(x.game_id,sort=True); n=len(ids)
    sums=np.column_stack([np.bincount(codes,weights=d,minlength=n) for d in diffs]); counts=np.bincount(codes,minlength=n)
    obs=np.array([d.mean() for d in diffs]); rng=np.random.default_rng(27800); boot=np.empty((draws,4))
    for i in range(draws):
        idx=rng.integers(0,n,n); boot[i]=sums[idx].sum(axis=0)/counts[idx].sum()
    raw=np.minimum(1.,2*(np.minimum((boot-obs<=-np.abs(obs)).sum(axis=0),(boot-obs>=np.abs(obs)).sum(axis=0))+1)/(draws+1))
    # The null-centered two-sided test compares |bootstrap - observed| to |observed|.
    raw=(1+(np.abs(boot-obs)>=np.abs(obs)).sum(axis=0))/(draws+1)
    adj=holm(raw)
    for j,s in enumerate(scores): s.update(difference=float(obs[j]),ci95=np.quantile(boot[:,j],[.025,.975]).tolist(),holm_p=float(adj[j]))
    return {'n':len(x),'games':n,'players':int(x.player_id.nunique()),'by_season':{str(k):int(v) for k,v in x.season.value_counts().sort_index().items()},'scores':scores,'calibration':cal}

def main():
    if SCORED.exists() or (HERE/'results.json').exists(): raise RuntimeError('already scored')
    for path in (PREREG,LOOK):
        committed=subprocess.check_output(['git','show',f'{COMMIT}:{path}'],cwd=ROOT)
        if committed != (ROOT/path).read_bytes(): raise RuntimeError('registered protocol differs from committed copy')
    plan=json.loads((ROOT/LOOK).read_text())
    if plan['status']!='PLANNED' or plan['sample_id']!='NFL-PUNT-RETURNERS-2022-2023-WEEKLY': raise RuntimeError('invalid planned look')
    paths=[ROOT/f'data/raw/nfl_week_{year}.csv' for year in range(2020,2024)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    x,counts=prepare(pd.concat([pd.read_csv(p,usecols=COLS,low_memory=False) for p in paths],ignore_index=True))
    result=calculate(x); result.update(exclusions=counts,input_sha256=hashes,prereg_commit=COMMIT)
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    entry={'record_type':'scored_look','status':'SCORED','round':27800,'family_id':plan['family_id'],'sample_id':plan['sample_id'],'family_look_index':1,'sample_look_index':1,'prereg_commit':COMMIT,'n':result['n'],'games':result['games'],'holm_p':[s['holm_p'] for s in result['scores']],'report':'research/codex_buckwild_2026-11-17/round_27800/REPORT.md','results':'research/codex_buckwild_2026-11-17/round_27800/results.json','paper_only':True,'note':'Previously exposed historical data, no matched prices; original 2024–25 plan withdrawn before outcome access.'}
    with SCORED.open('x') as f: f.write(json.dumps(entry,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()

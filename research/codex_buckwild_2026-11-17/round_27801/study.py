"""Preregistered returner joint comparison; historical files only."""
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PREREG = 'research/codex_buckwild_2026-11-17/round_27801/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NFL_R27801_RETURN_JOINT_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NFL_R27801_RETURN_JOINT_SCORED.jsonl'
COMMIT = '5d4cdffc4'
COLS = ['player_id','game_id','season','week','season_type','punt_returns','kickoff_returns']


def prepare(d):
    d = d[COLS].copy()
    for c in ('season','week','punt_returns','kickoff_returns'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    valid = (d.season_type.eq('REG') & d.player_id.notna() & d.game_id.notna()
             & d.season.isin(range(2020, 2024)) & d.week.between(1, 18))
    for c in ('season','week','punt_returns','kickoff_returns'):
        valid &= np.isfinite(d[c]) & d[c].ge(0) & d[c].eq(np.floor(d[c]))
    x = d.loc[valid].copy()
    counts = {'input_rows': len(d), 'invalid_or_missing': int((~valid).sum())}
    for cols, name in [(['player_id','game_id'],'duplicate_player_game'),
                       (['player_id','season','week'],'duplicate_player_week')]:
        before = len(x)
        x = x.loc[~x.duplicated(cols, keep=False)].copy()
        counts[name] = before - len(x)
    x = x.sort_values(['player_id','season','week'], kind='stable')
    group = x.groupby('player_id', sort=False)
    x['n'] = group.punt_returns.transform(lambda s: s.shift().rolling(8, min_periods=5).count())
    x['mean_punt'] = group.punt_returns.transform(lambda s: s.shift().rolling(8, min_periods=5).mean())
    for col, dest in [('punt_returns','pa'),('kickoff_returns','pb')]:
        event = x[col].ge(1).astype(float)
        prior = event.groupby(x.player_id, sort=False).transform(lambda s: s.shift().rolling(8, min_periods=5).sum())
        x[dest] = (1 + prior) / (2 + x['n'])
    before = len(x)
    x = x.loc[x.season.isin([2022,2023]) & x.mean_punt.ge(.5)].copy()
    counts['history_or_evaluation_excluded'] = before - len(x)
    return x, counts


def forecasts(a,b):
    base = np.asarray(a) * np.asarray(b)
    return base, base * (1 - .5 * (1 - np.asarray(a)) * (1 - np.asarray(b)))


def calculate(x):
    if x.empty: raise ValueError('No eligible observations; stop without retuning')
    a,b = forecasts(x.pa.to_numpy(), x.pb.to_numpy())
    y = ((x.punt_returns.to_numpy() >= 1) & (x.kickoff_returns.to_numpy() >= 1)).astype(float)
    diff=[]; scores=[]
    for metric in ('brier','log_loss'):
        if metric == 'brier': la=(a-y)**2; lb=(b-y)**2
        else:
            aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
            la=-(y*np.log(aa)+(1-y)*np.log1p(-aa))
            lb=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        diff.append(lb-la)
        scores.append({'metric':metric,'baseline':float(la.mean()),'candidate':float(lb.mean())})
    codes, ids = pd.factorize(x.game_id, sort=True); n=len(ids)
    sums=np.column_stack([np.bincount(codes,weights=d,minlength=n) for d in diff])
    counts=np.bincount(codes,minlength=n)
    obs=np.array([d.mean() for d in diff]); rng=np.random.default_rng(27801)
    boot=np.empty((5000,2))
    for i in range(len(boot)):
        ix=rng.integers(0,n,n); boot[i]=sums[ix].sum(axis=0)/counts[ix].sum()
    raw=(1+(np.abs(boot-obs)>=np.abs(obs)).sum(axis=0))/(len(boot)+1)
    order=np.argsort(raw); adj=np.empty(2); last=0.
    for i,j in enumerate(order):
        last=max(last,min(1.,(2-i)*raw[j])); adj[j]=last
    for j,s in enumerate(scores):
        s.update(difference=float(obs[j]),ci95=np.quantile(boot[:,j],[.025,.975]).tolist(),holm_p=float(adj[j]))
    mask=(b>=.7)&(b<=.9)
    return {'n':len(x),'games':n,'players':int(x.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in x.season.value_counts().sort_index().items()},
            'scores':scores,'observed_joint':float(y.mean()),'baseline_joint_mean':float(a.mean()),
            'candidate_joint_mean':float(b.mean()),'calibration_70_90':{'n':int(mask.sum()),
            'mean_p':float(b[mask].mean()) if mask.any() else None,'hit_rate':float(y[mask].mean()) if mask.any() else None}}


def main():
    if SCORED.exists() or (HERE/'results.json').exists(): raise RuntimeError('already scored')
    for p in (PREREG,LOOK):
        if subprocess.check_output(['git','show',f'{COMMIT}:{p}'],cwd=ROOT)!=(ROOT/p).read_bytes():
            raise RuntimeError('committed protocol differs')
    plan=json.loads((ROOT/LOOK).read_text())
    if plan['status']!='PLANNED' or plan['sample_look_index']!=2: raise RuntimeError('bad plan')
    paths=[ROOT/f'data/raw/nfl_week_{year}.csv' for year in range(2020,2024)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    x, exclusions=prepare(pd.concat([pd.read_csv(p,usecols=COLS,low_memory=False) for p in paths],ignore_index=True))
    res=calculate(x); res.update(exclusions=exclusions,input_sha256=hashes,prereg_commit=COMMIT)
    with (HERE/'results.json').open('x') as f: json.dump(res,f,indent=2,allow_nan=False); f.write('\n')
    entry={'record_type':'scored_look','status':'SCORED','round':27801,'family_id':plan['family_id'],
           'family_look_index':1,'sample_id':plan['sample_id'],'sample_look_index':2,'prereg_commit':COMMIT,
           'n':res['n'],'games':res['games'],'holm_p':[s['holm_p'] for s in res['scores']],
           'report':'research/codex_buckwild_2026-11-17/round_27801/REPORT.md',
           'results':'research/codex_buckwild_2026-11-17/round_27801/results.json',
           'note':'Overlapping R27800 returner sample; exposed history, no market or promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(entry,sort_keys=True)+'\n')
    print(json.dumps(res,indent=2))

if __name__=='__main__': main()

"""One registered, paper-only historical NFL joint-probability comparison."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27808_RB_JOINT_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27808_RB_JOINT_SCORED.jsonl'
FAMILY = 'nfl|rb_rush_over_receiving_under_joint|fgm_fixed_dependence'
SAMPLE = 'NFL-RB-RUSH40-RECUNDER20-2024-2025-PRIOR8'
COMMIT = '8701844e3'
COLS = ['player_id','position','season','week','season_type','game_id','rushing_yards','receiving_yards']


def custody():
    if SCORED.exists() or (OUT/'results.json').exists():
        raise RuntimeError('This look has already been scored')
    for path in (OUT/'PREREG.md', LOOK):
        committed = subprocess.check_output(['git','show',f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('Protocol or registration has changed')
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            if entry.get('status','').upper() == 'SCORED' and (entry.get('family_id') == FAMILY or entry.get('sample_id') == SAMPLE):
                raise RuntimeError(f'Prior matching score: {path}')


def prepare(data):
    d = data[COLS].copy()
    for c in ['season','week','rushing_yards','receiving_yards']:
        d[c] = pd.to_numeric(d[c],errors='coerce')
    good = (d.season.isin(range(2020,2026)) & d.week.between(1,18) &
            d.season_type.eq('REG') & d.position.eq('RB') &
            d[['player_id','game_id']].notna().all(axis=1) &
            np.isfinite(d.rushing_yards) & np.isfinite(d.receiving_yards))
    counts = {'input_rows':int(len(d)),'outside_scope_or_invalid':int((~good).sum())}
    x = d.loc[good].copy()
    for keys,name in [(['player_id','game_id'],'duplicate_player_game_rows_removed'),
                      (['player_id','season','week'],'duplicate_player_week_rows_removed')]:
        duplicate=x.duplicated(keys,keep=False)
        counts[name]=int(duplicate.sum())
        x=x.loc[~duplicate].copy()
    x=x.sort_values(['player_id','season','week','game_id'],kind='stable')
    x['rush_success']=(x.rushing_yards>=40).astype(int)
    x['rec_success']=(x.receiving_yards<20).astype(int)
    grouped=x.groupby('player_id',sort=False)
    n=grouped.rush_success.transform(lambda s: s.shift().rolling(8,min_periods=5).count())
    for col,name in [('rush_success','p'),('rec_success','q')]:
        total=grouped[col].transform(lambda s: s.shift().rolling(8,min_periods=5).sum())
        x[name]=(total+1)/(n+2)
    eligible=x.season.isin([2024,2025]) & x.p.notna() & x.q.notna()
    counts['not_test_or_insufficient_history']=int((~eligible).sum())
    return x.loc[eligible].copy(),counts


def probabilities(p,q):
    p,q=np.asarray(p,dtype=float),np.asarray(q,dtype=float)
    if np.any(~np.isfinite(p)) or np.any(~np.isfinite(q)) or np.any((p<0)|(p>1)|(q<0)|(q>1)):
        raise ValueError('Invalid marginal probability')
    return p*q,p*q*(1+0.5*(1-p)*(1-q))


def holm(p):
    p=np.asarray(p); out=np.zeros(len(p)); last=0.
    for rank,i in enumerate(np.argsort(p)):
        last=max(last,min(1.,(len(p)-rank)*p[i])); out[i]=last
    return out


def calculate(x,draws=5000):
    if x.empty: raise ValueError('No eligible observations')
    codes,games=pd.factorize(x.game_id,sort=True); ng=len(games)
    if ng<2: raise ValueError('At least two games required')
    weights=np.random.default_rng(27808).multinomial(ng,np.full(ng,1/ng),size=draws)
    denom=weights@np.bincount(codes,minlength=ng)
    p,q=x.p.to_numpy(),x.q.to_numpy()
    base,cand=probabilities(p,q)
    y=(x.rush_success*x.rec_success).to_numpy()
    band=(cand>=.7)&(cand<=.9)
    scores=[]; pvalues=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': a,b=(base-y)**2,(cand-y)**2
        else:
            p0,p1=np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a=-(y*np.log(p0)+(1-y)*np.log1p(-p0))
            b=-(y*np.log(p1)+(1-y)*np.log1p(-p1))
        delta=b-a; point=float(delta.mean())
        boot=(weights@np.bincount(codes,weights=delta,minlength=ng))/denom
        pv=(1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1)
        pvalues.append(pv)
        scores.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':point,'game_ci95':np.quantile(boot,[.025,.975]).tolist()})
    for row,pv in zip(scores,holm(pvalues)): row['holm_p']=float(pv)
    return {'n_player_games':len(x),'n_games':ng,'n_players':int(x.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
            'joint_hit':float(y.mean()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),
            'rush_p_mean':float(p.mean()),'rush_hit':float(x.rush_success.mean()),
            'rec_under_p_mean':float(q.mean()),'rec_under_hit':float(x.rec_success.mean()),
            'candidate_70_90':{'n':int(band.sum()),'mean':float(cand[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},'scores':scores}


def main():
    custody()
    files=[ROOT/f'data/raw/nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    data=pd.concat([pd.read_csv(p,usecols=COLS,low_memory=False) for p in files],ignore_index=True)
    x,counts=prepare(data); results=calculate(x)
    results.update({'counts':counts,'sources_sha256':hashes,'prereg_commit':COMMIT})
    with (OUT/'results.json').open('x') as f:
        json.dump(results,f,indent=2); f.write('\n')
    print(json.dumps(results,indent=2))

if __name__=='__main__': main()

"""Single registered historical quarterback rushing/sacks comparison."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27814_QB_RUSH_SACKS_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27814_QB_RUSH_SACKS_SCORED.jsonl'
FAMILY = 'nfl|qb_rushing_sacks_joint|fixed_fgm'
SAMPLE = 'NFL-QB-RUSH20-SACKS2-2024-2025-PRIOR8'
COMMIT = 'e954bd9c5'
COLS = ['player_id','position','season','week','season_type','game_id','team','attempts','rushing_yards','sacks_suffered']


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Already scored; refusing to repeat look')
    for path in (HERE / 'PREREG.md', LOOK):
        saved = subprocess.check_output(['git','show',f'{COMMIT}:{path.relative_to(ROOT)}'],cwd=ROOT)
        if saved != path.read_bytes(): raise RuntimeError('Committed registration mismatch')
    record = json.loads(LOOK.read_text())
    if record['status'] != 'PLANNED' or record['family_id'] != FAMILY or record['sample_id'] != SAMPLE:
        raise RuntimeError('Invalid registration')
    for ident in (FAMILY,SAMPLE):
        for path in (LEDGER,ROOT / 'research/model_continuous/look_ledger/ledger.json'):
            cmd=['rg','-l','-F',ident,str(path)]
            if path.is_dir(): cmd += ['-g','*SCORED.jsonl']
            r=subprocess.run(cmd,text=True,capture_output=True)
            if r.returncode not in (0,1): raise RuntimeError('Ledger search failed')
            if r.stdout.strip(): raise RuntimeError('Prior scored family/sample look requires audit')


def prepare(data):
    x=data[COLS].copy()
    for c in ('season','week','attempts','rushing_yards','sacks_suffered'):
        x[c]=pd.to_numeric(x[c],errors='coerce')
    good=x.season.isin(range(2020,2026)) & x.week.between(1,18) & x.season_type.eq('REG') & x.position.eq('QB')
    for c in ('player_id','game_id','team'):
        good &= x[c].notna() & x[c].astype('string').str.strip().ne('').fillna(False)
    for c in ('attempts','rushing_yards','sacks_suffered'): good &= np.isfinite(x[c])
    good &= x.attempts.ge(0) & x.sacks_suffered.ge(0) & x.sacks_suffered.eq(np.floor(x.sacks_suffered))
    counts={'input_rows':len(x),'outside_scope_or_invalid':int((~good).sum())}
    x=x.loc[good].copy()
    for keys,name in [(['player_id','game_id'],'duplicate_player_game_rows'),(['player_id','season','week'],'duplicate_player_week_rows')]:
        dup=x.duplicated(keys,keep=False); counts[name]=int(dup.sum()); x=x.loc[~dup].copy()
    x=x.sort_values(['player_id','season','week','game_id'],kind='stable')
    x['rush_hit']=x.rushing_yards.ge(20).astype(int)
    x['sack_hit']=x.sacks_suffered.ge(2).astype(int)
    g=x.groupby('player_id',sort=False)
    n=g.rush_hit.transform(lambda s:s.shift().rolling(8,min_periods=5).count())
    for event,prob in [('rush_hit','p'),('sack_hit','q')]:
        x[prob]=(g[event].transform(lambda s:s.shift().rolling(8,min_periods=5).sum())+1)/(n+2)
    x['prior_attempts']=g.attempts.transform(lambda s:s.shift().rolling(8,min_periods=5).mean())
    x=x.loc[x.season.isin([2024,2025]) & x.p.notna()].copy()
    counts['qualified_qb_rows']=len(x)
    metadata=x.groupby(['game_id','team'])[['season','week']].nunique()
    bad=metadata.index[(metadata>1).any(axis=1)]
    counts['inconsistent_team_games']=len(bad)
    x=x.loc[~pd.MultiIndex.from_frame(x[['game_id','team']]).isin(bad)].copy()
    x=x.sort_values(['game_id','team','prior_attempts','player_id'],ascending=[True,True,False,True],kind='stable')
    x=x.drop_duplicates(['game_id','team'],keep='first')
    counts['selected_team_games']=len(x)
    return x,counts


def probabilities(p,q):
    p,q=np.asarray(p,dtype=float),np.asarray(q,dtype=float)
    if np.any(~np.isfinite(p)) or np.any(~np.isfinite(q)) or np.any((p<0)|(p>1)|(q<0)|(q>1)):
        raise ValueError('Invalid marginals')
    return p*q,p*q*(1+.5*(1-p)*(1-q))


def holm(values):
    out=np.zeros(len(values)); last=0.
    for rank,idx in enumerate(np.argsort(values)):
        last=max(last,min(1.,(len(values)-rank)*values[idx]));out[idx]=last
    return out


def calculate(z,draws=5000):
    if z.empty: raise ValueError('No eligible team-games')
    codes,games=pd.factorize(z.game_id,sort=True); n=len(games)
    if n<2: raise ValueError('Insufficient games')
    weights=np.random.default_rng(27814).multinomial(n,np.full(n,1/n),size=draws)
    denom=weights @ np.bincount(codes,minlength=n)
    p,q=z.p.to_numpy(float),z.q.to_numpy(float)
    a,b=probabilities(p,q); y=(z.rush_hit*z.sack_hit).to_numpy(float)
    scores=[]; pvals=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': base,cand=(a-y)**2,(b-y)**2
        else:
            aa,bb=np.clip(a,.001,.999),np.clip(b,.001,.999)
            base=-(y*np.log(aa)+(1-y)*np.log1p(-aa));cand=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        diff=cand-base; point=float(diff.mean())
        boot=(weights @ np.bincount(codes,weights=diff,minlength=n))/denom
        pvals.append((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
        scores.append({'metric':metric,'baseline':float(base.mean()),'candidate':float(cand.mean()),'difference':point,'game_ci95':np.quantile(boot,[.025,.975]).tolist()})
    for score,pvalue in zip(scores,holm(pvals)): score['holm_p']=float(pvalue)
    band=(b>=.70)&(b<=.90)
    return {'n_team_games':len(z),'n_games':n,'n_qbs':int(z.player_id.nunique()),'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},'rush_p':float(p.mean()),'rush_hits':int(z.rush_hit.sum()),'sack_p':float(q.mean()),'sack_hits':int(z.sack_hit.sum()),'joint_independence_p':float(a.mean()),'joint_candidate_p':float(b.mean()),'joint_hits':int(y.sum()),'candidate_70_90':{'n':int(band.sum()),'mean':float(b[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},'scores':scores}


def main():
    custody()
    files=[ROOT / f'data/raw/nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    data=pd.concat([pd.read_csv(p,usecols=COLS,low_memory=False) for p in files],ignore_index=True)
    z,counts=prepare(data); result=calculate(z)
    result.update(counts=counts,sources_sha256=hashes,prereg_commit=COMMIT)
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    record={'record_type':'scored_look','status':'SCORED','round':27814,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':1,'max_scored_looks':3,'prereg_commit':COMMIT,'n_team_games':result['n_team_games'],'n_games':result['n_games'],'holm_p':[s['holm_p'] for s in result['scores']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'note':'Exposed historical data; retrospective appearance selection; no prices or promotion.'}
    with SCORED.open('x') as f:f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()

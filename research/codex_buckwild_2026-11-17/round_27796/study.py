"""Exposed historical sack-marginal calibration; no live sources or writes."""
from pathlib import Path
import hashlib, importlib.util, json, subprocess
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
REG=ROOT/'research/codex_manager/look_ledger/NFL_R27796_DL_SACK_PLATT_LOOK.jsonl'
SCORED=ROOT/'research/codex_manager/look_ledger/NFL_R27796_DL_SACK_PLATT_SCORED.jsonl'
PREV=ROOT/'research/codex_buckwild_2026-11-17/round_27773'
COMMIT='26f6e0790'

def prepare(d):
    s=pd.to_numeric(d.def_sacks,errors='coerce')
    season=pd.to_numeric(d.season,errors='coerce')
    week=pd.to_numeric(d.week,errors='coerce')
    ok=(d.season_type.eq('REG') & d.position.isin(['DL','DE','DT','NT']) & d.player_id.notna() & d.game_id.notna() & d.team.notna() & np.isfinite(s) & (s>=0) & np.isclose(2*s,np.round(2*s)) & np.isfinite(season) & np.isfinite(week))
    x=d.loc[ok,['player_id','game_id','team','season','week']].copy()
    x['credits']=2*s[ok].astype(float); x['season']=season[ok].astype(int); x['week']=week[ok].astype(int)
    counts={'input_rows':len(d),'invalid_or_other_rows':int((~ok).sum())}
    for keys,name in [(['player_id','game_id'],'duplicate_player_game_rows_removed'),(['player_id','season','week'],'duplicate_player_week_rows_removed')]:
        n=len(x); x=x.loc[~x.duplicated(keys,keep=False)].copy(); counts[name]=n-len(x)
    x=x.sort_values(['player_id','season','week'],kind='stable')
    x['mu']=x.groupby('player_id',sort=False).credits.transform(lambda z:z.shift(1).rolling(8,min_periods=5).mean())
    x=x.loc[x.season.ge(2022)&x.mu.notna()].copy()
    g=x.groupby(['game_id','team']); bad=(g.season.transform('nunique')!=1)|(g.week.transform('nunique')!=1)
    counts['inconsistent_game_team_rows_removed']=int(bad.sum())
    x=x.loc[~bad].sort_values(['game_id','team','mu','player_id'],ascending=[True,True,False,True],kind='stable')
    x['rank']=x.groupby(['game_id','team']).cumcount(); x=x[x['rank']<2].copy()
    sizes=x.groupby(['game_id','team']).player_id.transform('size'); x=x.loc[sizes==2].copy()
    return x,counts

def forecast(x):
    x=x.copy()
    x['base']=np.clip(1-(1+x.mu.to_numpy()/4)**-4,.001,.999)
    x['z']=np.log(x.base/(1-x.base)); x['y']=(x.credits>=1).astype(int)
    x['candidate']=np.nan
    folds=[]
    for season,week in sorted(set(map(tuple,x.loc[x.season.isin([2024,2025]),['season','week']].to_numpy()))):
        prior=(x.season<season)|((x.season==season)&(x.week<week))
        target=(x.season==season)&(x.week==week)
        train=x.loc[prior]; test=x.loc[target]
        if train.y.nunique()!=2: raise ValueError('training fold lacks both classes')
        model=LogisticRegression(C=1,solver='lbfgs',max_iter=1000)
        model.fit(train[['z']],train.y)
        x.loc[target,'candidate']=model.predict_proba(test[['z']])[:,1]
        folds.append({'season':int(season),'week':int(week),'training_rows':len(train),'test_rows':len(test),'intercept':float(model.intercept_[0]),'coefficient':float(model.coef_[0,0])})
    result=x.loc[x.season.isin([2024,2025])].copy()
    if result.candidate.isna().any() or not len(result): raise ValueError('incomplete forecasts')
    return result,folds

def metrics(x):
    a=x.base.to_numpy(); b=x.candidate.to_numpy(); y=x.y.to_numpy()
    codes,games=pd.factorize(x.game_id,sort=True); n=len(games)
    weights=np.random.default_rng(27796).multinomial(n,np.full(n,1/n),size=5000)
    denom=weights@np.bincount(codes,minlength=n)
    rows=[]
    for name in ['brier','log_loss']:
        if name=='brier': la=(a-y)**2; lb=(b-y)**2
        else:
            aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
            la=-(y*np.log(aa)+(1-y)*np.log1p(-aa)); lb=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        delta=lb-la; point=float(delta.mean()); boot=(weights@np.bincount(codes,weights=delta,minlength=n))/denom
        pv=float((1+np.count_nonzero(abs(boot-point)>=abs(point)))/5001)
        rows.append({'metric':name,'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist(),'raw_p':pv})
    prev=0
    for rank,i in enumerate(np.argsort([r['raw_p'] for r in rows])):
        prev=max(prev,min(1.,(len(rows)-rank)*rows[i]['raw_p'])); rows[i]['holm_p']=prev
    band=(b>=.7)&(b<=.9)
    return {'metrics':rows,'baseline_mean_p':float(a.mean()),'candidate_mean_p':float(b.mean()),'hit_rate':float(y.mean()),'hits':int(y.sum()),'candidate_70_90':{'n':int(band.sum()),'mean_p':float(b[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None}}

def main():
    if SCORED.exists() or (OUT/'results.json').exists(): raise RuntimeError('look already scored; do not repeat')
    record=json.loads(REG.read_text())
    if record.get('status')!='PLANNED' or record.get('round')!=27796: raise RuntimeError('missing registration')
    for p in [OUT/'PREREG.md',REG]:
        content=subprocess.check_output(['git','show',f'{COMMIT}:{p.relative_to(ROOT)}'],cwd=ROOT)
        if content!=p.read_bytes(): raise RuntimeError('registration does not match committed version')
    files=[ROOT/'data/raw'/f'nfl_week_{yr}.csv' for yr in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    prior=json.loads((PREV/'results.json').read_text())
    if hashes!=prior['sources_sha256']: raise RuntimeError('input hashes differ from R27773')
    cols=['player_id','game_id','team','season','week','season_type','position','def_sacks']
    d=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x,counts=prepare(d)
    spec=importlib.util.spec_from_file_location('previous_study',PREV/'study.py'); old=importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
    pairs,old_counts=old.prepare(d)
    actual=x[x.season.isin([2024,2025])]
    identities=set(map(tuple,actual[['game_id','team','player_id']].to_numpy()))
    expected={(r.game_id,r.team,getattr(r,f'player_id_{i}')) for r in pairs.itertuples(index=False) for i in (1,2)}
    if identities!=expected or len(actual)!=2*len(pairs) or len(pairs)!=1085 or actual.game_id.nunique()!=544: raise RuntimeError('R27773 sample identity mismatch')
    test,folds=forecast(x)
    counts.update({'test_rows':len(test),'games':int(test.game_id.nunique()),'players':int(test.player_id.nunique()),'pairs':len(pairs),'rows_by_season':{str(k):int(v) for k,v in test.groupby('season').size().items()}})
    result={'prereg_commit':COMMIT,'sources_sha256':hashes,'counts':counts,'folds':folds,**metrics(test)}
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('folds','sources_sha256')},indent=2))

if __name__=='__main__':main()

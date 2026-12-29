"""Registered unpriced college player-points coefficient research; paper only."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SAMPLE = 'NCAAB-PLAYER-POINTS-ENCODED-2024-R113'
spec = importlib.util.spec_from_file_location('r111', HERE.parent / 'round_111/study.py')
r111 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r111)
PLAYER_COLS = ['game_id','season','season_type','game_date','athlete_id','team_id','opponent_team_id','minutes','points']
TERMS = ('b2b','form','matchup','coaching')


def player_features(players):
    """Inputs are valid rows sorted by player/date, score history ends two days prior."""
    p = players.sort_values(['athlete_id','game_date','game_id']).copy()
    records=[]
    for _, g in p.groupby('athlete_id',sort=False):
        dates = g.game_date.to_numpy(dtype='datetime64[D]')
        values = g.points.to_numpy(float)
        for i in range(len(g)):
            j = np.searchsorted(dates,dates[i]-np.timedelta64(2,'D'),side='right')
            old=values[max(0,j-10):j]
            if len(old)<7:
                records.append((np.nan,np.nan,np.nan));continue
            avg=float(old.mean());ew=float(old[0]);alpha=1-2**(-1/3)
            for value in old[1:]:ew=(1-alpha)*ew+alpha*value
            records.append((avg,max(5.,float(old.std(ddof=1))),float(np.clip(np.log((ew+1)/(avg+1)),-1,1))))
    p[['mean','sd','form']]=np.array(records)
    return p


def assemble(players,team_games):
    p=players[PLAYER_COLS].copy()
    for c in PLAYER_COLS:
        if c!='game_date':p[c]=pd.to_numeric(p[c],errors='coerce')
    p['game_date']=pd.to_datetime(p.game_date,errors='coerce')
    good=p.game_date.notna() & p.season_type.eq(2) & p.minutes.gt(0) & np.isfinite(p.minutes)
    for c in ('game_id','athlete_id','team_id','opponent_team_id','points'):
        good &= np.isfinite(p[c]) & (p[c]==np.floor(p[c])) & (p[c]>=0 if c=='points' else p[c]>0)
    p=p[good].copy()
    p=p[~p.duplicated(['athlete_id','game_date'],keep=False)].copy()
    p=player_features(p)
    tg,conflicts=r111.prepare(team_games)
    x=r111.team_features(tg)
    own=tg[['game_id','team_id','opponent_team_id','game_date']].merge(x[['game_id','team_id','b2b']],on=['game_id','team_id'],validate='one_to_one')
    opp=x[['game_id','team_id','allowed']].rename(columns={'team_id':'opponent_team_id','allowed':'opp_allowed'})
    own=own.merge(opp,on=['game_id','opponent_team_id'],validate='one_to_one')
    own['matchup']=np.clip((own.opp_allowed-70)/20,-2,2)
    p=p.merge(own,on=['game_id','team_id','opponent_team_id','game_date'],validate='many_to_one').dropna(subset=['mean','sd','form'])
    out=[]
    for t in (10,20):
        q=p.copy();q['threshold']=t;q['p']=np.clip(1-ndtr((t-.5-q['mean'])/q['sd']),.001,.999);q['y']=(q.points>=t).astype(int);q['coaching']=np.nan;out.append(q)
    return pd.concat(out,ignore_index=True),conflicts


def score(rows,draws=5000,coef_draws=500):
    test=rows[rows.season.eq(2024)].copy()
    months=sorted(test.game_date.dt.to_period('M').unique())
    result={'families':{},'evaluation_months':[str(m) for m in months]};metrics=[]
    for term in TERMS:
        if term=='coaching':
            result['families'][term]={'status':'unavailable: dated coaching history absent'};metrics.extend([None,None]);continue
        parts=[];folds=[];last_train=None
        for m in months:
            first=m.to_timestamp();tr=rows[(rows.game_date<first-pd.Timedelta(days=1)) & rows[term].notna()];te=test[(test.game_date.dt.to_period('M')==m)&test[term].notna()].copy()
            info={'month':str(m),'training_events':len(tr),'training_games':int(tr.game_id.nunique()),'evaluation_events':len(te),'evaluation_games':int(te.game_id.nunique())}
            if len(tr)<100 or tr.game_id.nunique()<20 or tr.y.nunique()<2 or tr[term].nunique()<2 or len(te)==0:
                info['status']='unavailable';folds.append(info);continue
            beta=r111.fit(tr,term);te['beta']=beta;parts.append(te);last_train=tr;info.update(status='scored',coefficient=beta);folds.append(info)
        if not parts:
            result['families'][term]={'status':'unavailable: no valid folds','folds':folds};metrics.extend([None,None]);continue
        ev=pd.concat(parts,ignore_index=True)
        # compare() accepts a scalar; per-fold betas are incorporated as one scaled feature.
        ev['offset_effect']=ev[term]*ev.beta
        comps=r111.compare(ev,1.,'offset_effect',draws=draws,seed=11302)
        # Reject numerically degenerate paired effects, which do not support bootstrap inference.
        from scipy.special import expit,logit
        cand=np.clip(expit(logit(ev.p.to_numpy())+ev.offset_effect.to_numpy()),.001,.999)
        baseline=ev.p.to_numpy();y=ev.y.to_numpy()
        for j,diff in enumerate(((-y*np.log(cand)-(1-y)*np.log1p(-cand))-(-y*np.log(baseline)-(1-y)*np.log1p(-baseline)),(cand-y)**2-(baseline-y)**2)):
            if np.ptp(diff)<1e-14:comps[j]['_p']=1.;comps[j]['ci95']=None;comps[j]['inference']='unavailable: degenerate differences'
        ci=r111.coefficient_interval(last_train,term,draws=coef_draws,seed=11301)
        result['families'][term]={'status':'scored','folds':folds,'evaluation_events':len(ev),'evaluation_games':int(ev.game_id.nunique()),'last_fold_coefficient_ci':ci,'metrics':comps};metrics.extend(comps)
    for m,adj in zip(metrics,r111.holm([1 if x is None else x['_p'] for x in metrics])):
        if m is not None:del m['_p'];m['holm_p']=float(adj)
    return result


def main():
    if (HERE/'results.json').exists():raise RuntimeError('already scored')
    records=[json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    if sum(r.get('sample_id')==SAMPLE and r.get('status')=='PLANNED_EXPLORATORY' for r in records)!=1:raise RuntimeError('planned look missing or duplicated')
    if any(r.get('sample_id')==SAMPLE and str(r.get('status','')).startswith('SCORED') for r in records):raise RuntimeError('look consumed')
    inputs={};hashes={}
    for typ,cols in [('player',PLAYER_COLS),('team',r111.COLS)]:
        frames=[]
        for season in (2023,2024):
            path=Path(f'data/cbb/{typ}_box_{season}.parquet')
            frame=pq.read_table(path,columns=cols).to_pandas();frames.append(frame)
            hashes[str(path)]=hashlib.sha256(pd.util.hash_pandas_object(frame,index=False).values.tobytes()).hexdigest()
        inputs[typ]=pd.concat(frames,ignore_index=True)
    rows,conflicts=assemble(inputs['player'],inputs['team']);out=score(rows)
    out.update(source_selected_rows_sha256=hashes,assembled_events=len(rows),conflicting_team_games_removed=conflicts)
    (HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))

if __name__=='__main__':main()

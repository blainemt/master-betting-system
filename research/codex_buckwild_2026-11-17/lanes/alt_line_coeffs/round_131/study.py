"""Registered 2020–21 team total coefficients; historical and unpriced."""
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SAMPLE = 'NCAAB-TEAM-TOTAL-2020-21-R131'
spec = importlib.util.spec_from_file_location('r111', HERE.parent/'round_111/study.py')
r111 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r111)
TERMS = ('b2b','form','matchup','coaching')

def training_mask(rows, first):
    return rows.game_date < first-pd.Timedelta(days=1)

def bootstrap_comparisons(frame, draws=2000, seed=13102):
    y=frame.y.to_numpy(float); p=frame.p.to_numpy(float); q=frame.candidate.to_numpy(float)
    idx,games=pd.factorize(frame.game_id,sort=True); n=len(games); counts=np.bincount(idx,minlength=n)
    rng=np.random.default_rng(seed); output=[]
    for metric in ('log_loss','brier'):
        if metric=='log_loss':
            base=-y*np.log(p)-(1-y)*np.log1p(-p); cand=-y*np.log(q)-(1-y)*np.log1p(-q)
        else:
            base=(p-y)**2; cand=(q-y)**2
        delta=cand-base; obs=float(delta.mean()); sums=np.bincount(idx,weights=delta,minlength=n); boots=[]
        for start in range(0,draws,50):
            w=rng.multinomial(n,np.full(n,1/n),size=min(50,draws-start)); boots.extend((w@sums/(w@counts)).tolist())
        boots=np.asarray(boots); degenerate=np.ptp(boots)<1e-14
        output.append({'metric':metric,'base':float(base.mean()),'candidate':float(cand.mean()),'delta':obs,
            'ci95':None if degenerate else np.quantile(boots,[.025,.975]).tolist(),
            '_p':1. if degenerate else float((1+np.count_nonzero(np.abs(boots-obs)>=abs(obs)))/(draws+1)),
            'inference':'unavailable: degenerate' if degenerate else 'paired game bootstrap'})
    return output

def evaluate(rows, draws=2000, coefficient_draws=200):
    months=sorted(rows.game_date.dt.to_period('M').unique()); result={}; metrics=[]
    for term in TERMS:
        if term=='coaching':
            result[term]={'status':'unavailable: no dated coaching history'}; metrics.extend([None,None]); continue
        folds=[];parts=[];last_train=None
        for month in months:
            first=month.to_timestamp()
            train=rows[training_mask(rows,first)&rows[term].notna()]
            test=rows[(rows.game_date>=first)&(rows.game_date<first+pd.offsets.MonthBegin())&rows[term].notna()].copy()
            fold={'month':str(month),'training_events':len(train),'training_games':int(train.game_id.nunique()),'evaluation_events':len(test),'evaluation_games':int(test.game_id.nunique())}
            if len(train)<100 or train.game_id.nunique()<20 or len(test)<100 or test.game_id.nunique()<20:
                fold['status']='unavailable: sample size';folds.append(fold);continue
            try: beta=r111.fit(train,term)
            except ValueError as exc:
                fold['status']='unavailable: '+str(exc);folds.append(fold);continue
            test['candidate']=np.clip(expit(logit(test.p.to_numpy(float))+beta*test[term].to_numpy(float)),.001,.999)
            fold.update(status='scored',coefficient=beta);folds.append(fold);parts.append(test);last_train=train
        if not parts:
            result[term]={'status':'unavailable: no eligible folds','folds':folds};metrics.extend([None,None]);continue
        ev=pd.concat(parts,ignore_index=True)
        f={'status':'scored','events':len(ev),'games':int(ev.game_id.nunique()),'folds':folds,'metrics':bootstrap_comparisons(ev,draws=draws)}
        # Require 180 successful game-resampled fits as specified for this study.
        idx,ids=pd.factorize(last_train.game_id,sort=True);n=len(ids);rng=np.random.default_rng(13101);betas=[]
        for _ in range(coefficient_draws):
            w=rng.multinomial(n,np.full(n,1/n))[idx]
            try:betas.append(r111.fit(last_train,term,w))
            except ValueError:pass
        f['last_coefficient_bootstrap']={'successful':len(betas),'ci95':np.quantile(betas,[.025,.975]).tolist() if len(betas)>=180 else None}
        result[term]=f;metrics.extend(f['metrics'])
    adj=r111.holm([m['_p'] if m is not None else 1. for m in metrics])
    for m,p in zip(metrics,adj):
        if m is not None:del m['_p'];m['holm_p']=float(p)
    return result

def main():
    if (HERE/'results.json').exists():raise RuntimeError('look already scored')
    recs=[json.loads(s) for s in LEDGER.read_text().splitlines() if s.strip()]
    if sum(r.get('sample_id')==SAMPLE and r.get('status')=='PLANNED_EXPLORATORY' for r in recs)!=1:raise RuntimeError('missing or duplicate planned look')
    if any(r.get('sample_id')==SAMPLE and str(r.get('status','')).startswith('SCORED') for r in recs):raise RuntimeError('sample already scored')
    for term in ('b2b_fatigue','ewm3_recent_form','opponent_points_allowed'):
        f='ncaab|team_total_alt|'+term
        if sum(r.get('record_type')=='scored_look' and (r.get('family_id')==f or f in r.get('family_ids',[])) for r in recs)!=2:raise RuntimeError('family count changed: expected two prior scored looks')
    source=HERE/'team_box_2021.parquet';raw=pq.read_table(source,columns=r111.COLS,filters=[('season','=',2021)]).to_pandas()
    digest=hashlib.sha256(source.read_bytes()).hexdigest(); games,conflicts=r111.prepare(raw);rows=r111.assemble(games)
    if not rows.season.eq(2021).all():raise RuntimeError('unexpected season')
    out={'label':'EXPLORATORY unpriced','source_url':'https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_mens_college_basketball_team_boxscores/team_box_2021.parquet','source_sha256':digest,'raw_rows':len(raw),'valid_team_game_rows':len(games),'conflicting_games_removed':conflicts,'assembled_events':len(rows),'families':evaluate(rows)}
    (HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()

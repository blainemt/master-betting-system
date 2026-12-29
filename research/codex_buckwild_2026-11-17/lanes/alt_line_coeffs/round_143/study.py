"""One preregistered exploratory NBA field-goal interaction look."""
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SAMPLE = 'NBA-FIELD-GOALS-MADE-2004-05-R142'
FAMILIES = ('nba|player_field_goals_made_alt|b2b_x_ewm3_form_interaction', 'nba|player_field_goals_made_alt|matchup_x_baseline_favorite_orientation')
SOURCE_HASH = 'fa9340e813a4856227dd1c760b5f781f14ba31c4a4f62e9529c625de20a0586f'
spec = importlib.util.spec_from_file_location('r142', HERE.parent/'round_142/study.py')
r142 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r142)


def features(rows, kind):
    if kind == 'fatigue_form':
        out = rows.copy(); out['interaction'] = out.b2b * out.form
    elif kind == 'matchup_orientation':
        out = rows.dropna(subset=['matchup']).copy(); out['orientation'] = np.sign(out.p-.5)
        out['interaction'] = out.matchup * out.orientation
    else: raise ValueError('unknown interaction')
    return out


def columns(kind, full):
    base = {'fatigue_form':['b2b','form'], 'matchup_orientation':['matchup','orientation']}[kind]
    return base + (['interaction'] if full else [])


def fit(frame, kind, full, weights=None):
    x=frame[columns(kind, full)].to_numpy(float);y=frame.y.to_numpy(float);off=logit(frame.p.to_numpy(float))
    w=np.ones(len(y)) if weights is None else np.asarray(weights,float);active=w>0
    if w.sum()<=0 or np.unique(y[active]).size<2 or any(np.ptp(x[active,i])<1e-12 for i in range(x.shape[1])): raise ValueError('degenerate training set')
    def objective(beta):
        z=off+x@beta
        return np.dot(w,np.logaddexp(0,z)-y*z)/w.sum()+.005*np.dot(beta,beta), x.T@(w*(expit(z)-y))/w.sum()+.01*beta
    result=minimize(objective,np.zeros(x.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':1000,'ftol':1e-12,'gtol':1e-9})
    if not result.success or not np.isfinite(result.x).all(): raise ValueError('fit failed')
    return result.x


def predict(frame, kind, beta):
    return np.clip(expit(logit(frame.p.to_numpy(float))+frame[columns(kind,len(beta)==3)].to_numpy(float)@beta),.001,.999)


def training_mask(rows, first):
    return rows.date < first-pd.Timedelta(days=1)


def evaluate(rows, kind, draws=2000, coefficient_draws=200):
    rows=features(rows,kind); months=sorted(rows.date.dt.tz_localize(None).dt.to_period('M').unique()); parts=[];folds=[];last_train=None
    for month in months:
        first=month.to_timestamp().tz_localize('UTC')
        train=rows[training_mask(rows,first)]; test=rows[(rows.date>=first)&(rows.date<first+pd.offsets.MonthBegin())].copy()
        info={'month':str(month),'train_events':len(train),'train_games':int(train.gid.nunique()),'test_events':len(test),'test_games':int(test.gid.nunique())}
        if len(train)<100 or train.gid.nunique()<20 or test.empty:
            info['status']='unavailable: insufficient observations';folds.append(info);continue
        try: b0=fit(train,kind,False);b1=fit(train,kind,True)
        except ValueError as exc: info['status']='unavailable: '+str(exc);folds.append(info);continue
        test['main_p']=predict(test,kind,b0);test['full_p']=predict(test,kind,b1);parts.append(test);last_train=train
        info.update(status='scored',main_coefficients=b0.tolist(),full_coefficients=b1.tolist());folds.append(info)
    if not parts:return {'status':'unavailable: no eligible folds','folds':folds,'metrics':[]}
    ev=pd.concat(parts,ignore_index=True);y=ev.y.to_numpy(float);p=ev.p.to_numpy(float);q=ev.main_p.to_numpy(float);z=ev.full_p.to_numpy(float)
    ids,games=pd.factorize(ev.gid,sort=True);n=len(games);counts=np.bincount(ids,minlength=n);rng=np.random.default_rng(14302 if kind=='fatigue_form' else 14303);metrics=[]
    for metric in ('log_loss','brier'):
        def loss(v):return (v-y)**2 if metric=='brier' else -y*np.log(v)-(1-y)*np.log1p(-v)
        base,main,full=loss(p),loss(q),loss(z);diff=full-main;obs=float(diff.mean());sums=np.bincount(ids,weights=diff,minlength=n);boots=[]
        for start in range(0,draws,50):
            w=rng.multinomial(n,np.full(n,1/n),size=min(50,draws-start));boots.extend((w@sums/(w@counts)).tolist())
        boots=np.asarray(boots); degenerate=np.ptp(boots)<1e-14
        metrics.append({'metric':metric,'base':float(base.mean()),'main':float(main.mean()),'full':float(full.mean()),'delta_full_minus_main':obs,'ci95':None if degenerate else np.quantile(boots,[.025,.975]).tolist(),'raw_for_holm':1. if degenerate else float((1+np.count_nonzero(np.abs(boots-obs)>=abs(obs)))/(draws+1))})
    ids,train_games=pd.factorize(last_train.gid,sort=True);nt=len(train_games);rng=np.random.default_rng(14311 if kind=='fatigue_form' else 14312);betas=[]
    for _ in range(coefficient_draws):
        w=rng.multinomial(nt,np.full(nt,1/nt))[ids]
        try:betas.append(float(fit(last_train,kind,True,w)[2]))
        except ValueError:pass
    return {'status':'scored','evaluation_events':len(ev),'evaluation_games':n,'folds':folds,'metrics':metrics,'last_fold_interaction_bootstrap':{'successful':len(betas),'ci95':np.quantile(betas,[.025,.975]).tolist() if len(betas)>=int(coefficient_draws*.9) else None}}


def check_ledger(records):
    own=[r for r in records if r.get('round')==143 and r.get('lane')=='alt_line_coeffs']
    if len(own)!=1 or own[0].get('record_type')!='planned_look' or own[0].get('status')!='PLANNED_EXPLORATORY' or own[0].get('sample_id')!=SAMPLE or own[0].get('family_ids')!=list(FAMILIES): raise RuntimeError('missing, duplicated or consumed registration')
    if own[0].get('prereg_sha256')!=hashlib.sha256((HERE/'PREREG.md').read_bytes()).hexdigest(): raise RuntimeError('prereg hash mismatch')
    if any((r.get('record_type') in ('scored_look','planned_look') or r.get('status')=='CLOSED') and r is not own[0] and (r.get('family_id') in FAMILIES or any(f in FAMILIES for f in r.get('family_ids',[]))) for r in records): raise RuntimeError('interaction family already registered or closed')
    overlap=[r for r in records if r.get('record_type')=='scored_look' and ('2004-05' in str(r.get('sample_id','')) or '2004-2005' in str(r.get('sample_id','')))]
    if len(overlap)!=1 or overlap[0].get('round')!=142 or overlap[0].get('sample_id')!=SAMPLE: raise RuntimeError('overlapping sample count changed')
    if any(r.get('status')=='CLOSED' and ('2004-05' in str(r.get('sample_id','')) or '2004-2005' in str(r.get('sample_id',''))) for r in records): raise RuntimeError('overlapping sample closed')
    if any(r is not own[0] and r.get('record_type')=='planned_look' and r.get('round')!=142 and ('2004-05' in str(r.get('sample_id','')) or '2004-2005' in str(r.get('sample_id',''))) for r in records): raise RuntimeError('another overlapping look planned')
    samples=json.loads(Path('research/model_continuous/look_ledger/ledger.json').read_text())['samples']
    if any('2004-05' in str(r.get('sample_id','')) or '2004-2005' in str(r.get('sample_id','')) or any(f in str(r) for f in FAMILIES) for r in samples): raise RuntimeError('potential original ledger overlap')


def main():
    import subprocess
    if (HERE/'results.json').exists():raise RuntimeError('result already exists')
    prereg=HERE/'PREREG.md'; rel=str(prereg.relative_to(Path.cwd()))
    subprocess.run(['git','cat-file','-e','aa4208096:'+rel],check=True)
    subprocess.run(['git','diff','--quiet','aa4208096','--',rel],check=True)
    check_ledger([json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()])
    source=r142.SOURCE; digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if digest!=SOURCE_HASH:raise RuntimeError('source hash mismatch')
    cols=['game_id','athlete_id','team_id','opponent_team_id','game_date','season','season_type','did_not_play','minutes','field_goals_made']
    data=pd.read_parquet(source,columns=cols);data=data.loc[(data.season==2005)&(data.season_type==2)].copy()
    data=data.rename(columns={'game_id':'gid','athlete_id':'pid','team_id':'team','opponent_team_id':'opp','game_date':'date','did_not_play':'dnp','minutes':'min','field_goals_made':'field_made'})[r142.COLS]
    events,counts=r142.assemble(data);results={k:evaluate(events,k) for k in ('fatigue_form','matchup_orientation')}
    items=[m for result in results.values() for m in (result['metrics'] if result['metrics'] else [None,None])]
    for item,adj in zip(items,r142.holm([x['raw_for_holm'] if x else 1. for x in items])):
        if item is not None:del item['raw_for_holm'];item['holm_p']=float(adj)
    out={'sample':SAMPLE,'source_sha256':digest,'counts':counts,'assembled_events':len(events),'results':results}
    with (HERE/'results.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()

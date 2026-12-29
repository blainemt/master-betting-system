"""One preregistered exploratory NBA PRA interaction look."""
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
SAMPLE = 'NBA-PRA-2003-04-R145'
FAMILIES = ('nba|player_points_rebounds_assists_alt|b2b_x_ewm3_form_interaction', 'nba|player_points_rebounds_assists_alt|matchup_x_baseline_favorite_orientation')
spec = importlib.util.spec_from_file_location('r142', HERE.parent/'round_144/study.py')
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


def check_ledger(records, legacy):
    own=[r for r in records if r.get('round')==145 and r.get('lane')=='alt_line_coeffs']
    if len(own)!=1 or own[0].get('record_type')!='planned_look' or own[0].get('status')!='PLANNED_EXPLORATORY' or own[0].get('sample_id')!=SAMPLE or own[0].get('family_ids')!=list(FAMILIES): raise RuntimeError('missing, duplicated or consumed registration')
    if own[0].get('prereg_sha256')!=hashlib.sha256((HERE/'PREREG.md').read_bytes()).hexdigest(): raise RuntimeError('prereg hash mismatch')
    for r in records:
        if r is own[0]: continue
        raw=json.dumps(r).lower()
        if '2003-04' in raw or '2003-2004' in raw or any(f in raw for f in FAMILIES):raise RuntimeError('unexpected sample or family registration')
    for r in legacy:
        raw=json.dumps(r).lower()
        if '2003-04' in raw or '2003-2004' in raw or any(f in raw for f in FAMILIES):raise RuntimeError('legacy overlap')


def main():
    import io, urllib.request, subprocess
    if (HERE/'results.json').exists() or (HERE/'player_pra_2004.parquet').exists(): raise RuntimeError('result or source already exists')
    prereg=HERE/'PREREG.md';rel=str(prereg.relative_to(Path.cwd()))
    subprocess.run(['git','cat-file','-e','fcc6d7578:'+rel],check=True)
    subprocess.run(['git','diff','--quiet','fcc6d7578','--',rel],check=True)
    legacy=json.loads(Path('research/model_continuous/look_ledger/ledger.json').read_text())['samples']
    check_ledger([json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()],legacy)
    url='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_2004.parquet'
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0'}),timeout=90) as response: raw=response.read(150_000_001)
    if len(raw)>150_000_000:raise RuntimeError('archive too large')
    cols=['game_id','athlete_id','team_id','opponent_team_id','game_date','season','season_type','did_not_play','minutes','points','rebounds','assists']
    data=pd.read_parquet(io.BytesIO(raw),columns=cols);data=data.loc[(data.season==2004)&(data.season_type==2)].copy()
    if data.empty:raise RuntimeError('no eligible season rows')
    source=HERE/'player_pra_2004.parquet';data.to_parquet(source,index=False)
    data=r142.components(data).rename(columns={'game_id':'gid','athlete_id':'pid','team_id':'team','opponent_team_id':'opp','game_date':'date','did_not_play':'dnp','minutes':'min'})
    # R144's assembler restricts to its own season ID; in-memory remap after the strict source filter.
    data['season']=2005
    events,counts=r142.assemble(data[r142.COLS]);results={k:evaluate(events,k) for k in ('fatigue_form','matchup_orientation')}
    items=[m for result in results.values() for m in (result['metrics'] if result['metrics'] else [None,None])]
    for item,adj in zip(items,r142.holm([x['raw_for_holm'] if x else 1. for x in items])):
        if item is not None: del item['raw_for_holm'];item['holm_p']=float(adj)
    out={'sample':SAMPLE,'source_url':url,'raw_sha256':hashlib.sha256(raw).hexdigest(),'selected_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'counts':counts,'assembled_events':len(events),'results':results}
    with (HERE/'results.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()

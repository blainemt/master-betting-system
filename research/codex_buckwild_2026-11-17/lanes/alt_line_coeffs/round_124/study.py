"""Preregistered exploratory college interaction; paper only."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SAMPLE = 'NCAAB-TEAM-TOTAL-2021-22-R122'
FAMILY = 'ncaab|player_points_alt|matchup_x_baseline_favorite_orientation'
spec = importlib.util.spec_from_file_location('r113', HERE.parent/'round_113/study.py')
r113 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r113)
r111 = r113.r111


def assemble(players, teams):
    # Crucially validate ALL appearances before making any prior-player state.
    games, conflicts = r111.prepare(teams)
    p = players.copy()
    for col in r113.PLAYER_COLS:
        if col != 'game_date':
            p[col] = pd.to_numeric(p[col], errors='coerce')
    p['game_date'] = pd.to_datetime(p.game_date, errors='coerce')
    valid = p.game_date.notna() & p.season_type.eq(2) & p.minutes.gt(0) & np.isfinite(p.minutes)
    for c in ('game_id','athlete_id','team_id','opponent_team_id','points'):
        valid &= np.isfinite(p[c]) & (p[c] == np.floor(p[c])) & (p[c] >= 0 if c == 'points' else p[c] > 0)
    p = p[valid].copy()
    p = p[~p.duplicated(['athlete_id','game_date'],keep=False)]
    p = p.merge(games[['game_id','team_id','opponent_team_id','game_date']], on=['game_id','team_id','opponent_team_id','game_date'], validate='many_to_one')
    # r113.assemble rebuilds team state; it receives already validated player history.
    events, _ = r113.assemble(p, teams)
    events = events.dropna(subset=['matchup']).copy()
    events['orientation'] = np.sign(events.p - .5)
    events['interaction'] = events.matchup * events.orientation
    return events, conflicts


def fit(frame, full, weights=None):
    names = ['matchup','orientation'] + (['interaction'] if full else [])
    x=frame[names].to_numpy(float); y=frame.y.to_numpy(float); offset=logit(frame.p.to_numpy(float))
    w=np.ones(len(y)) if weights is None else np.asarray(weights,float)
    active=w>0
    if w.sum()<=0 or np.unique(y[active]).size<2 or any(np.ptp(x[active,j])<1e-12 for j in range(x.shape[1])):
        raise ValueError('degenerate training set')
    def obj(beta):
        z=offset+x@beta
        return np.dot(w,np.logaddexp(0,z)-y*z)/w.sum()+.005*np.dot(beta,beta), x.T@(w*(expit(z)-y))/w.sum()+.01*beta
    out=minimize(obj,np.zeros(x.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':1000,'ftol':1e-12,'gtol':1e-9})
    if not out.success or not np.isfinite(out.x).all(): raise ValueError('fit failure')
    return out.x


def predict(frame, beta):
    names=['matchup','orientation']+(['interaction'] if len(beta)==3 else [])
    return np.clip(expit(logit(frame.p.to_numpy(float))+frame[names].to_numpy(float)@beta),.001,.999)


def evaluate(rows, draws=2000, coefficient_draws=200):
    test=rows[rows.season.eq(2022)].copy(); months=sorted(test.game_date.dt.to_period('M').unique()); parts=[]; folds=[]; last_train=None
    for month in months:
        first=month.to_timestamp()
        tr=rows[rows.game_date < first-pd.Timedelta(days=1)]
        te=test[test.game_date.dt.to_period('M').eq(month)].copy()
        info={'month':str(month),'training_events':len(tr),'training_games':int(tr.game_id.nunique()),'evaluation_events':len(te),'evaluation_games':int(te.game_id.nunique())}
        if len(tr)<100 or tr.game_id.nunique()<20 or len(te)==0:
            info['status']='unavailable: sample size';folds.append(info);continue
        try:
            b0=fit(tr,False);b1=fit(tr,True)
        except ValueError as exc:
            info['status']='unavailable: '+str(exc);folds.append(info);continue
        te['main_p']=predict(te,b0);te['full_p']=predict(te,b1);parts.append(te);last_train=tr
        info.update(status='scored',main_coefficients=b0.tolist(),full_coefficients=b1.tolist());folds.append(info)
    if not parts:return {'status':'unavailable: no eligible folds','folds':folds}
    ev=pd.concat(parts,ignore_index=True);y=ev.y.to_numpy(float); p=ev.p.to_numpy(float); q=ev.main_p.to_numpy(float); z=ev.full_p.to_numpy(float)
    ids,games=pd.factorize(ev.game_id,sort=True); n=len(games);counts=np.bincount(ids,minlength=n);rng=np.random.default_rng(12402); metrics=[]
    for metric in ('log_loss','brier'):
        def loss(v): return (v-y)**2 if metric=='brier' else -y*np.log(v)-(1-y)*np.log1p(-v)
        base,main,full=loss(p),loss(q),loss(z);diff=full-main; obs=float(diff.mean()); sums=np.bincount(ids,weights=diff,minlength=n);boots=[]
        for start in range(0,draws,50):
            w=rng.multinomial(n,np.full(n,1/n),size=min(50,draws-start));boots.extend((w@sums/(w@counts)).tolist())
        boots=np.array(boots); degenerate=np.ptp(boots)<1e-14
        metrics.append({'metric':metric,'base':float(base.mean()),'main':float(main.mean()),'full':float(full.mean()),'delta_full_minus_main':obs,'ci95':None if degenerate else np.quantile(boots,[.025,.975]).tolist(),'raw_for_holm':1. if degenerate else float((1+np.count_nonzero(np.abs(boots-obs)>=abs(obs)))/(draws+1)),'inference':'unavailable: degenerate' if degenerate else 'game bootstrap'})
    for item,adj in zip(metrics,r111.holm([m['raw_for_holm'] for m in metrics])):
        del item['raw_for_holm'];item['holm_p']=float(adj)
    indices,train_games=pd.factorize(last_train.game_id,sort=True); ntrain=len(train_games);rng=np.random.default_rng(12401);betas=[]
    for _ in range(coefficient_draws):
        weights=rng.multinomial(ntrain,np.full(ntrain,1/ntrain))[indices]
        try:betas.append(float(fit(last_train,True,weights)[2]))
        except ValueError:pass
    return {'status':'scored','evaluation_events':len(ev),'evaluation_games':n,'folds':folds,'metrics':metrics,'last_fold_interaction_bootstrap':{'successful':len(betas),'ci95':np.quantile(betas,[.025,.975]).tolist() if len(betas)>=180 else None}}



def main():
    if (HERE/'results.json').exists(): raise RuntimeError('already scored')
    ledger=[json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    if sum(r.get('round')==124 and r.get('lane')=='alt_line_coeffs' and r.get('family_id')==FAMILY and r.get('status')=='PLANNED_EXPLORATORY' for r in ledger)!=1: raise RuntimeError('planned look missing')
    scored=[r for r in ledger if r.get('record_type')=='scored_look']
    if sum(r.get('sample_id')==SAMPLE for r in scored)!=2 or sum(r.get('family_id')==FAMILY or FAMILY in r.get('family_ids',[]) for r in scored)!=0: raise RuntimeError('sample or family changed')
    inputs={}; hashes={}
    for kind,cols,path in [('player',r113.PLAYER_COLS,HERE/'player_box_2022.parquet'),('team',r111.COLS,HERE.parent/'round_122/team_box_2022.parquet')]:
        hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        inputs[kind]=pq.read_table(path,columns=cols,filters=[('season','=',2022)]).to_pandas()
    rows,conflicts=assemble(inputs['player'],inputs['team']); out=evaluate(rows)
    out.update(label='EXPLORATORY, unpriced',sample=SAMPLE,source_file_sha256=hashes,assembled_events=len(rows),conflicting_team_games_removed=conflicts)
    with (HERE/'results.json').open('x') as f: json.dump(out,f,indent=2); f.write('\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()

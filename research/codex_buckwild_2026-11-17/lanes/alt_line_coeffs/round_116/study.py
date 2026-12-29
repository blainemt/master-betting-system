"""Preregistered exploratory team-total interaction; no live access."""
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
FAMILY = 'ncaab|team_total_alt|b2b_x_ewm3_form_interaction'
SAMPLE = 'NCAAB-TEAM-TOTAL-2022-23-R116'
spec = importlib.util.spec_from_file_location('r111', HERE.parent / 'round_111/study.py')
r111 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r111)

def assemble(raw):
    games, conflicts = r111.prepare(raw)
    events = r111.assemble(games)
    events['interaction'] = events.b2b * events.form
    return events, conflicts

def fit(frame, full, weights=None):
    names = ['b2b','form'] + (['interaction'] if full else [])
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
    names=['b2b','form']+(['interaction'] if len(beta)==3 else [])
    return np.clip(expit(logit(frame.p.to_numpy(float))+frame[names].to_numpy(float)@beta),.001,.999)


def evaluate(rows, draws=5000, coefficient_draws=500):
    test=rows[rows.season.eq(2023)].copy(); months=sorted(test.game_date.dt.to_period('M').unique()); parts=[]; folds=[]; last_train=None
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
    ids,games=pd.factorize(ev.game_id,sort=True); n=len(games);counts=np.bincount(ids,minlength=n);rng=np.random.default_rng(11402); metrics=[]
    for metric in ('log_loss','brier'):
        def loss(v): return (v-y)**2 if metric=='brier' else -y*np.log(v)-(1-y)*np.log1p(-v)
        base,main,full=loss(p),loss(q),loss(z);diff=full-main; obs=float(diff.mean()); sums=np.bincount(ids,weights=diff,minlength=n);boots=[]
        for start in range(0,draws,50):
            w=rng.multinomial(n,np.full(n,1/n),size=min(50,draws-start));boots.extend((w@sums/(w@counts)).tolist())
        boots=np.array(boots); degenerate=np.ptp(boots)<1e-14
        metrics.append({'metric':metric,'base':float(base.mean()),'main':float(main.mean()),'full':float(full.mean()),'delta_full_minus_main':obs,'ci95':None if degenerate else np.quantile(boots,[.025,.975]).tolist(),'raw_for_holm':1. if degenerate else float((1+np.count_nonzero(np.abs(boots-obs)>=abs(obs)))/(draws+1)),'inference':'unavailable: degenerate' if degenerate else 'game bootstrap'})
    for item,adj in zip(metrics,r111.holm([m['raw_for_holm'] for m in metrics])):
        del item['raw_for_holm'];item['holm_p']=float(adj)
    indices,train_games=pd.factorize(last_train.game_id,sort=True); ntrain=len(train_games);rng=np.random.default_rng(11401);betas=[]
    for _ in range(coefficient_draws):
        weights=rng.multinomial(ntrain,np.full(ntrain,1/ntrain))[indices]
        try:betas.append(float(fit(last_train,True,weights)[2]))
        except ValueError:pass
    return {'status':'scored','evaluation_events':len(ev),'evaluation_games':n,'folds':folds,'metrics':metrics,'last_fold_interaction_bootstrap':{'successful':len(betas),'ci95':np.quantile(betas,[.025,.975]).tolist() if len(betas)>=450 else None}}


def main():
    if (HERE / 'results.json').exists(): raise RuntimeError('look already scored')
    records = [json.loads(s) for s in LEDGER.read_text().splitlines() if s.strip()]
    planned = [r for r in records if r.get('round') == 116 and r.get('family_id') == FAMILY and r.get('status') == 'PLANNED_EXPLORATORY']
    if len(planned) != 1 or any(r.get('sample_id') == SAMPLE and str(r.get('status', '')).startswith('SCORED') for r in records):
        raise RuntimeError('look absent, duplicated, or consumed')
    path = Path('data/cbb/team_box_2023.parquet')
    frame = pq.read_table(path, columns=r111.COLS).to_pandas()
    digest = hashlib.sha256(pd.util.hash_pandas_object(frame, index=False).values.tobytes()).hexdigest()
    events, conflicts = assemble(frame)
    out = evaluate(events)
    out.update(source_selected_rows_sha256={str(path): digest}, assembled_events=len(events), conflicting_team_games_removed=conflicts)
    (HERE / 'results.json').write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out, indent=2))

if __name__ == '__main__': main()

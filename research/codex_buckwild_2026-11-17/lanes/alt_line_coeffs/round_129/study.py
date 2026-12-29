"""One registered unpriced historical matchup-by-baseline-favorite interaction look."""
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
SAMPLE = 'NBA-REBOUNDS-2020-21-R128'
FAMILY = 'nba|player_rebounds_alt|matchup_x_baseline_favorite_orientation'
spec = importlib.util.spec_from_file_location('r128', HERE.parent / 'round_128/study.py')
r128 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r128)


def features(rows):
    result = rows.dropna(subset=['matchup']).copy()
    result['orientation'] = np.sign(result.p - .5)
    result['interaction'] = result.matchup * result.orientation
    return result


def fit(frame, full, weights=None):
    cols = ['matchup', 'orientation'] + (['interaction'] if full else [])
    x = frame[cols].to_numpy(float); y = frame.y.to_numpy(float); offset = logit(frame.p.to_numpy(float))
    w = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    active = w > 0
    if w.sum() <= 0 or np.unique(y[active]).size < 2 or any(np.ptp(x[active, i]) < 1e-12 for i in range(x.shape[1])):
        raise ValueError('degenerate training set')
    def objective(beta):
        z = offset + x @ beta
        return np.dot(w, np.logaddexp(0, z) - y*z)/w.sum() + .005*np.dot(beta,beta), x.T @ (w*(expit(z)-y))/w.sum() + .01*beta
    res = minimize(objective, np.zeros(len(cols)), jac=True, method='L-BFGS-B', options={'maxiter':1000, 'ftol':1e-12, 'gtol':1e-9})
    if not res.success or not np.isfinite(res.x).all(): raise ValueError('fit failure')
    return res.x


def predict(frame, beta):
    cols = ['matchup', 'orientation'] + (['interaction'] if len(beta) == 3 else [])
    return np.clip(expit(logit(frame.p.to_numpy(float)) + frame[cols].to_numpy(float) @ beta), .001, .999)


def training_mask(rows, first):
    return rows.date < first - pd.Timedelta(days=1)


def evaluate(rows, draws=2000, coefficient_draws=200):
    rows = features(rows); months = sorted(rows.date.dt.tz_localize(None).dt.to_period('M').unique())
    parts=[]; folds=[]; last_train=None
    for month in months:
        first=month.to_timestamp().tz_localize('UTC')
        tr=rows[training_mask(rows,first)]; te=rows[(rows.date>=first)&(rows.date<first+pd.offsets.MonthBegin())].copy()
        info={'month':str(month),'train_events':len(tr),'train_games':int(tr.gid.nunique()),'test_events':len(te),'test_games':int(te.gid.nunique())}
        if len(tr)<100 or tr.gid.nunique()<20 or te.empty:
            info['status']='unavailable: sample size';folds.append(info);continue
        try: b0=fit(tr,False);b1=fit(tr,True)
        except ValueError as exc:
            info['status']='unavailable: '+str(exc);folds.append(info);continue
        te['main_p']=predict(te,b0);te['full_p']=predict(te,b1);parts.append(te);last_train=tr
        info.update(status='scored',main_coefficients=b0.tolist(),full_coefficients=b1.tolist());folds.append(info)
    if not parts:return {'status':'unavailable: no eligible folds','folds':folds}
    ev=pd.concat(parts,ignore_index=True); y=ev.y.to_numpy(float);p=ev.p.to_numpy(float);q=ev.main_p.to_numpy(float);z=ev.full_p.to_numpy(float)
    ids,games=pd.factorize(ev.gid,sort=True);n=len(games);counts=np.bincount(ids,minlength=n);rng=np.random.default_rng(12902);metrics=[]
    for metric in ('log_loss','brier'):
        def loss(v):return (v-y)**2 if metric=='brier' else -y*np.log(v)-(1-y)*np.log1p(-v)
        base,main,full=loss(p),loss(q),loss(z);diff=full-main;obs=float(diff.mean());sums=np.bincount(ids,weights=diff,minlength=n);boots=[]
        for start in range(0,draws,50):
            w=rng.multinomial(n,np.full(n,1/n),size=min(50,draws-start));boots.extend((w@sums/(w@counts)).tolist())
        boots=np.asarray(boots); degenerate=np.ptp(boots)<1e-14
        metrics.append({'metric':metric,'base':float(base.mean()),'main':float(main.mean()),'full':float(full.mean()),'delta_full_minus_main':obs,'ci95':None if degenerate else np.quantile(boots,[.025,.975]).tolist(),'raw_for_holm':1. if degenerate else float((1+np.count_nonzero(np.abs(boots-obs)>=abs(obs)))/(draws+1)),'inference':'unavailable: degenerate' if degenerate else 'game bootstrap'})
    for item,adj in zip(metrics,r128.holm([m['raw_for_holm'] for m in metrics])):
        del item['raw_for_holm'];item['holm_p']=float(adj)
    codes,train_games=pd.factorize(last_train.gid,sort=True);nt=len(train_games);rng=np.random.default_rng(12901);betas=[]
    for _ in range(coefficient_draws):
        w=rng.multinomial(nt,np.full(nt,1/nt))[codes]
        try:betas.append(float(fit(last_train,True,w)[2]))
        except ValueError:pass
    return {'status':'scored','evaluation_events':len(ev),'evaluation_games':n,'folds':folds,'metrics':metrics,'last_fold_interaction_bootstrap':{'successful':len(betas),'ci95':np.quantile(betas,[.025,.975]).tolist() if len(betas)>=int(coefficient_draws*.9) else None}}


def main():
    if (HERE/'results.json').exists():raise RuntimeError('look already scored')
    ledger=[json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    if sum(r.get('round')==129 and r.get('lane')=='alt_line_coeffs' and r.get('family_id')==FAMILY and r.get('status')=='PLANNED_EXPLORATORY' for r in ledger)!=1:raise RuntimeError('planned registration missing')
    if any(r.get('round')==129 and r.get('lane')=='alt_line_coeffs' and str(r.get('status','')).startswith('SCORED') for r in ledger):raise RuntimeError('look consumed')
    scored=[r for r in ledger if str(r.get('status','')).startswith('SCORED')]
    if sum(r.get('sample_id')==SAMPLE for r in scored)!=1 or sum(r.get('family_id')==FAMILY or FAMILY in r.get('family_ids',[]) for r in scored)!=0:raise RuntimeError('sample or family look count changed')
    source=HERE.parent/'round_128/player_box_2021.parquet'
    columns=['game_id','athlete_id','team_id','opponent_team_id','game_date','season','season_type','did_not_play','minutes','rebounds']
    data=pd.read_parquet(source,columns=columns)
    data=data.loc[(data.season==2021)&(data.season_type==2)].copy()
    data=data.rename(columns={'game_id':'gid','athlete_id':'pid','team_id':'team','opponent_team_id':'opp','game_date':'date','did_not_play':'dnp','minutes':'min','rebounds':'reb'})[r128.COLS]
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    events,counts=r128.assemble(data);out=evaluate(events);out.update(sample=SAMPLE,source_file_sha256=digest,counts=counts,assembled_events=len(events))
    with (HERE/'results.json').open('x') as f: json.dump(out,f,indent=2); f.write('\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()

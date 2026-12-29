"""One-shot paper-only registered study; inputs restricted before box-file access."""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr

HERE = Path(__file__).resolve().parent
SCHEDULE = Path('research/ideas/data_dig/clean/schedule_rest_flags_2026-27.parquet')
BOXES = Path('data/raw/nba_v2/box')
CUTOFF = pd.Timestamp('2026-11-14', tz='UTC')
FOLD = pd.Timestamp('2026-11-01', tz='UTC')
TRAIN_END = pd.Timestamp('2026-10-30', tz='UTC')


def hist_features(history):
    a = np.asarray(history[-10:], dtype=float)
    if len(a) < 3:
        return None
    mean = a.mean()
    sd = max(float(a.std(ddof=1)), 2.)
    alpha = 1 - 2 ** (-1 / 3)
    ewm = a[0]
    for value in a[1:]:
        ewm = (1-alpha)*ewm + alpha*value
    form = np.clip(np.log((ewm + .5)/(mean + .5)), -1.5, 1.5)
    p = np.clip(1 - ndtr((np.array([4.5, 9.5]) - mean)/sd), .001, .999)
    return p, form


def assemble(rows):
    """rows are valid event/team/player/rebounds records; only prior UTC dates enter."""
    rows = sorted(rows, key=lambda r: (r['tip'], r['gid'], r['pid']))
    histories = {}
    out = []
    for r in rows:
        h = histories.setdefault(r['pid'], [])
        prior = [v for d,v in h if (r['tip'].date()-d).days >= 2]
        feat = hist_features(prior)
        if feat is not None:
            p, form = feat
            for i, threshold in enumerate((5,10)):
                out.append({'gid':r['gid'], 'tip':r['tip'], 'p':float(p[i]),
                            'y':int(r['rebounds']>=threshold), 'b2b':float(r['b2b']),
                            'form':float(form), 'threshold':threshold})
        h.append((r['tip'].date(),r['rebounds']))
    return pd.DataFrame(out)


def fit(df, interaction=True, weights=None):
    b, f = df.b2b.to_numpy(float), df.form.to_numpy(float)
    x = np.column_stack((b, f, b*f)) if interaction else np.column_stack((b,f))
    y, offset = df.y.to_numpy(float), logit(df.p.to_numpy(float))
    w = np.ones(len(y)) if weights is None else np.asarray(weights,dtype=float)
    if w.sum() == 0 or np.unique(y[w>0]).size < 2 or any(np.std(x[w>0,j]) < 1e-12 for j in range(x.shape[1])):
        raise ValueError('degenerate fit')
    def objective(beta):
        z = offset+x@beta
        value = np.dot(w,np.logaddexp(0,z)-y*z)/w.sum()+.005*np.dot(beta,beta)
        grad = x.T@(w*(expit(z)-y))/w.sum()+.01*beta
        return value, grad
    opt = minimize(objective, np.zeros(x.shape[1]), jac=True, method='L-BFGS-B', options={'maxiter':1000,'ftol':1e-12,'gtol':1e-9})
    if not opt.success or not np.isfinite(opt.x).all():
        raise ValueError('optimizer failure')
    return opt.x


def predict(df, coef):
    b,f=df.b2b.to_numpy(float),df.form.to_numpy(float)
    x=np.column_stack((b,f,b*f)) if len(coef)==3 else np.column_stack((b,f))
    return np.clip(expit(logit(df.p.to_numpy(float))+x@coef),.001,.999)


def losses(y,p):
    p=np.clip(np.asarray(p),.001,.999)
    y=np.asarray(y)
    return {'log_loss':-(y*np.log(p)+(1-y)*np.log1p(-p)), 'brier':(p-y)**2}


def holm(p):
    p=np.asarray(p,dtype=float); ix=np.argsort(p); out=np.empty(len(p)); run=0.
    for rank,i in enumerate(ix):
        run=max(run,(len(p)-rank)*p[i]);out[i]=min(run,1.)
    return out


def bootstrap_deltas(frame, full, nested, draws=5000, seed=112):
    yf=frame.y.to_numpy(); ll_full=losses(yf,full); ll_nested=losses(yf,nested); ll_base=losses(yf,frame.p)
    pairs=[('vs_main','log_loss',ll_full['log_loss']-ll_nested['log_loss']),
           ('vs_main','brier',ll_full['brier']-ll_nested['brier']),
           ('vs_base','log_loss',ll_full['log_loss']-ll_base['log_loss']),
           ('vs_base','brier',ll_full['brier']-ll_base['brier'])]
    codes, games = pd.factorize(frame.gid,sort=True); n=len(games)
    counts=np.bincount(codes,minlength=n); rng=np.random.default_rng(seed)
    selections=rng.integers(0,n,size=(draws,n)); result=[]
    for name,metric,d in pairs:
        sums=np.bincount(codes,weights=d,minlength=n); observed=float(d.mean())
        boot=sums[selections].sum(axis=1)/counts[selections].sum(axis=1)
        centered=boot-observed
        p=(1+np.count_nonzero(np.abs(centered)>=abs(observed)))/(draws+1)
        result.append({'comparison':name,'metric':metric,'difference':observed,
                       'ci95':np.quantile(boot,[.025,.975]).tolist(),'p':float(p)})
    for r,p in zip(result,holm([r['p'] for r in result])):
        r.pop('p'); r['holm_p']=float(p)
    return result


def load_history():
    cols=['league','game_id','tip_utc','team','opp','b2b']
    table=pq.read_table(SCHEDULE,columns=cols).to_pandas()
    s=table[(table.league=='nba') & (table.tip_utc>=pd.Timestamp('2026-10-21',tz='UTC')) & (table.tip_utc<CUTOFF)].copy()
    if s.duplicated(['game_id','team']).any() or s.groupby('game_id').size().ne(2).any():
        raise ValueError('bad schedule identities')
    s=s.sort_values(['tip_utc','game_id','team']); rows=[]; excluded={'missing_boxes':0,'dnp_or_invalid':0}; hashes=[]
    for gid,g in s.groupby('game_id',sort=False):
        if g.tip_utc.nunique()!=1: raise ValueError('inconsistent tips')
        p=BOXES/(str(gid)+'.json')
        if not p.exists(): excluded['missing_boxes']+=1;continue
        raw=p.read_bytes();hashes.append((str(gid),hashlib.sha256(raw).hexdigest()));obj=json.loads(raw)
        teams={str(r.team):r for r in g.itertuples()}; box=obj['players']
        if len(box)!=2 or {v['team']['abbreviation'] for v in box}!=set(teams): raise ValueError('box team mismatch')
        seen=set()
        for tb in box:
            team=tb['team']['abbreviation']; spec=teams[team]; st=tb['statistics'][0]
            for a in st['athletes']:
                if a.get('didNotPlay') or not a.get('stats'): excluded['dnp_or_invalid']+=1;continue
                pid=str(a['athlete']['id'])
                if pid in seen: raise ValueError('duplicate player/game')
                seen.add(pid); d=dict(zip(st['keys'],a['stats']))
                try: minutes=float(d['minutes']); rebounds=float(d['rebounds'])
                except (KeyError,ValueError,TypeError): excluded['dnp_or_invalid']+=1;continue
                if not np.isfinite(minutes) or minutes<=0 or not np.isfinite(rebounds) or rebounds<0 or rebounds!=int(rebounds):
                    excluded['dnp_or_invalid']+=1;continue
                rows.append({'gid':str(gid),'tip':spec.tip_utc,'pid':pid,'rebounds':int(rebounds),'b2b':bool(spec.b2b)})
    meta={'scheduled_games':int(s.game_id.nunique()),'boxes_read':len(hashes),'exclusions':excluded,
          'schedule_projection_sha256':hashlib.sha256(s.to_csv(index=False).encode()).hexdigest(),
          'box_manifest_sha256':hashlib.sha256(json.dumps(hashes,separators=(',',':')).encode()).hexdigest()}
    return rows,meta


def run():
    out=HERE/'results.json'
    if out.exists(): raise RuntimeError('one-shot result exists; do not rerun')
    ledger=Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl').read_text()
    if not any(json.loads(line).get('round') == 112 and json.loads(line).get('record_type') == 'planned_look' for line in ledger.splitlines() if line): raise RuntimeError('missing advance registration')
    rows,meta=load_history(); df=assemble(rows)
    train=df[df.tip<TRAIN_END].copy(); test=df[(df.tip>=FOLD)&(df.tip<CUTOFF)].copy()
    meta.update({'valid_player_games':len(rows),'train_events':len(train),'train_games':int(train.gid.nunique()),'test_events':len(test),'test_games':int(test.gid.nunique()),'test_dates':int(test.tip.dt.date.nunique())})
    if len(train)<100 or train.gid.nunique()<20 or len(test)<100 or test.gid.nunique()<20: raise ValueError('preregistered sample gate failed: '+json.dumps(meta))
    nested,full=fit(train,False),fit(train,True)
    rng=np.random.default_rng(113); codes,games=pd.factorize(train.gid,sort=True); ci=[]
    for _ in range(500):
        weights=np.bincount(rng.integers(0,len(games),size=len(games)),minlength=len(games))[codes]
        try: ci.append(float(fit(train,True,weights)[2]))
        except ValueError: pass
    pred=predict(test,full); base=test.p.to_numpy(); mid=predict(test,nested); y=test.y.to_numpy()
    summarize=lambda p:{'log_loss':float(losses(y,p)['log_loss'].mean()),'brier':float(losses(y,p)['brier'].mean()),'mean_p':float(np.mean(p))}
    result={'status':'scored_exploratory','metadata':meta,'coefficient_full':full.tolist(),'coefficient_nested':nested.tolist(),
            'interaction_coef_bootstrap_success':len(ci),'interaction_coef_ci95':np.quantile(ci,[.025,.975]).tolist() if len(ci)>=450 else None,
            'observed_yes_rate':float(y.mean()),'scores':{'base':summarize(base),'main':summarize(mid),'interaction':summarize(pred)},
            'comparisons':bootstrap_deltas(test,pred,mid),'side_note':'YES and NO are complementary, with identical proper losses; not independent tests.'}
    with out.open('x') as f: json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': run()

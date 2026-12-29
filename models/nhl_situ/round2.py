"""Frozen cached-only NHL extension and calibration audit. No production mutations."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from models.nhl_situ import analysis as A
from models.nhl_situ.bootstrap import sums_draws, tail

OUT = Path(__file__).resolve().parents[2] / 'research/nhl_factors'


def metrics(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    out = dict(n=len(y), brier=float(np.mean((p-y)**2)), logloss=float(A.ll(p,y).mean()), bins=[])
    bucket = np.minimum((p*10).astype(int), 9)
    for i in range(10):
        lo = i/10
        k = bucket == i
        out['bins'].append(dict(lo=float(lo), hi=float(min(1,lo+.1)), n=int(k.sum()), pred=float(p[k].mean()) if k.any() else None, hit=float(y[k].mean()) if k.any() else None))
    out['ece'] = float(sum(b['n']*abs(b['pred']-b['hit']) for b in out['bins'] if b['n'])/len(y))
    return out


def fit(tr, col, kind):
    if len(tr)<100 or tr.y.nunique()<2: return None
    if kind == 'logistic':
        return LogisticRegression(C=1, max_iter=1000).fit(A.logit(tr[col].values).reshape(-1,1),tr.y)
    return IsotonicRegression(out_of_bounds='clip', y_min=1e-6, y_max=1-1e-6).fit(tr[col],tr.y)


def predict(m, x, kind):
    return m.predict_proba(A.logit(x.values).reshape(-1,1))[:,1] if kind=='logistic' else m.predict(x)


def calibration(d, col, production=False):
    d=d.dropna(subset=[col,'y','season']).copy()
    d=d[np.isfinite(d[col]) & d[col].between(0,1)]
    tr=d[d.season<2024]; sel=d[d.season==2024]; te=d[d.season>=2025]
    losses={}
    for kind in ('logistic','isotonic'):
        m=fit(tr,col,kind)
        if m is not None and len(sel): losses[kind]=float(A.ll(predict(m,sel[col],kind),sel.y).mean())
    if not losses and not production: return dict(status='unavailable earlier training',p=1.)
    kind=min(losses,key=losses.get) if losses else 'logistic'
    train=d[d.season<2025]; m=fit(train,col,kind)
    if m is None or not len(te): return dict(status='unavailable fit or confirmation',p=1.)
    p=predict(m,te[col],kind); raw=te[col].values; y=te.y.values
    delta=A.ll(raw,y)-A.ll(p,y)
    draws=sums_draws(np.column_stack([np.ones(len(te)),delta]),te.gid,A.RNG,A.B); draws=draws[:,1]/draws[:,0]
    base=metrics(raw,y); cal=metrics(p,y)
    r=dict(status='evaluated',kind=kind,selection_logloss=losses,train_n=len(train),train_max_date=str(train.date.max()),test_min_date=str(te.date.min()),counts=d.groupby('season').size().to_dict(),raw=base,calibrated=cal,p=tail(draws,delta.mean()),dll=float(delta.mean()),dll_ci=np.percentile(draws,[2.5,97.5]).tolist(),dbrier=base['brier']-cal['brier'],metric_gate=bool(cal['brier']<base['brier'] and cal['logloss']<base['logloss'] and cal['ece']<=base['ece']),production_baseline=production)
    if kind=='logistic': r['coef']=m.coef_.ravel().tolist();r['intercept']=m.intercept_.tolist()
    else:r['x']=m.X_thresholds_.tolist();r['y']=m.y_thresholds_.tolist()
    return r


def main():
    d=A.load_props()
    res=dict(factors={},calibration={},unavailable=['priced goals contracts','timestamped GSAx','confirmed same-day PP1/line assignments'],provenance={})
    for mk in ('SOG','PTS'):
        z=d[d.mkt==mk].copy(); z['cl']=z.gid
        df=pd.DataFrame(dict(r=z.y-z.market_p,y=z.y,p=z.market_p,dpos=z.med_over,dneg=z.med_under,season=z.season,cl=z.gid))
        for name,col in [('TOI','toi_prior'),('PPshare','pp_share5'),('PPtoi','pp_toi_ewm5'),('Home','home'),('OppAllowance','opp_ewm10')]:
            if name == 'OppAllowance':
                res['factors'][f'R2-{mk}-{name}']=dict(market=mk,feature=col,status='unavailable: opp_ewm10 is player opportunity, not opponent allowance',n=0,p=1.,paper={})
                continue
            s=z[col].astype(float);sel=z.season==2024;te=z.season>=2025
            r=A.corr_test(df[te],s[te]);r['p']=r.get('p') if r.get('p') is not None else 1.
            r.update(selection2024=A.corr_test(df[sel],s[sel]),paper=A.paper_factor(df,s),market=mk,feature=col)
            res['factors'][f'R2-{mk}-{name}']=r
        for col in ('C1','C2','poisson'):res['calibration'][f'R2-{mk}-{col}']=calibration(z,col)
    # Helpers load existing cache only; guard quotes cache presence before calling.
    root=OUT.parents[1]
    if not (root/'data/engine/quotes_nhl.pkl').exists(): raise RuntimeError('Missing quote cache; refusing cache builder')
    from engine import tailcal as T
    for mk,market in [('SOG','player_shots_on_goal'),('PTS','player_points')]:
        try:
            from models.nhl_situ.served_oof import load
            b=T.bundle('nhl',market)
            keys=d[d.mkt==mk][['gid','pid','line']].drop_duplicates()
            x=load(root,market,b.family,keys)
            res['calibration'][f'R2-{mk}-served']=calibration(x,'p',True)
            res['provenance'][mk]=dict(family=b.family,production_oof_replay=True,final_bundle_train_max_date=str(getattr(b,'train_max_date',None)),source='Retained fold-fitted probability arrays, exact fixed strikes only; final distribution never used',ship_allowed=False,reason='Baseline is raw served family, current incumbent tail-runtime calibration is separate. No claim of improvement over that incumbent. Missing 2026 OOF predictions and unsupported strikes stay unavailable.')
        except Exception as e:res['calibration'][f'R2-{mk}-served']=dict(status='unavailable',reason=type(e).__name__+': '+str(e),p=1.)
    (OUT/'round2.json').write_text(json.dumps(res,indent=2,allow_nan=False,default=lambda x:x.item() if hasattr(x,'item') else str(x)))
    print('Round2 complete',flush=True)

if __name__=='__main__':main()

"""Independent receipts, checkpoint calibration, tiers, timing and sanity checks."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import sys,json
from pathlib import Path
from collections import defaultdict
from datetime import date,timedelta
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from scipy.optimize import minimize
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.matchup_E_eval import OUT,RAW,metrics,gain
from engine.matchup.early_clinch import Profile,GROUPS,timing_distribution

def fit(train,test,cols,shuffle=False):
    x=train[cols].to_numpy(float);xt=test[cols].to_numpy(float);scale=np.maximum(x.std(axis=0),.1);x=np.clip(np.nan_to_num(x/scale),-10,10);xt=np.clip(np.nan_to_num(xt/scale),-10,10)
    y=train.y.to_numpy().copy()
    if shuffle:np.random.default_rng(103035).shuffle(y)
    off=logit(np.clip(train.p.to_numpy(),.001,.999));fold=test.cut.min()[:7]+'-01';age=(pd.Timestamp(fold)-pd.to_datetime(train.date)).dt.days.to_numpy();w=2**(-age/60)
    def obj(b):
        z=off+x@b;return np.sum(w*(np.logaddexp(0,z)-y*z))+10*b@b,x.T@(w*(expit(z)-y))+20*b
    opt=minimize(obj,np.zeros(len(cols)),jac=True,method='L-BFGS-B',options={'maxiter':100})
    return expit(logit(np.clip(test.p.to_numpy(),.001,.999))+np.clip(xt@opt.x,-.5,.5)),bool(opt.success)

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--sport',required=True);a=p.parse_args();sport=a.sport;prefix='E_'+sport.upper()
    df=pd.read_pickle(OUT/f'{prefix}_SCORED.pkl.gz');feature_file=OUT/f'{prefix}_FEATURES_WITH_OCT30.pkl.gz';features=pd.read_pickle(feature_file if feature_file.exists() else OUT/f'{prefix}_FEATURES.pkl.gz');panel=pd.read_pickle(RAW/f'{sport}_panel.pkl.gz');panel['path']=panel.path.apply(lambda p:np.asarray(p,dtype=np.float32))
    assert not panel.duplicated(['game','player','stat']).any()
    assert np.isfinite(panel.full.to_numpy()).all()
    assert (df.features_asof<df.cut).all() and (df.cut<=df.date).all()
    assert np.isfinite(df[['p','empirical_blend']+list(GROUPS)].to_numpy()).all()
    fits=json.loads((OUT/f'{prefix}_FITS.json').read_text());assert all(r['train_max_date']<r['fold'] for r in fits if r['status']=='fit')
    checks=dict(feature_rows=len(features),scored_rows=len(df),unique_panel_key=True,finite_outcomes_probabilities=True,all_feature_dates_strictly_before_cut=True,all_cut_dates_no_later_than_target=True,all_fit_dates_strictly_before_month=True,fit_receipts=len(fits),source_vintage_certified=False)
    if sport=='cfb' and (OUT/'E_CFB_POSTED_SCORED.pkl.gz').exists():df=pd.concat([df,pd.read_pickle(OUT/'E_CFB_POSTED_SCORED.pkl.gz')],ignore_index=True)
    tiers={};phases={};markets={}
    for cohort,z in df.groupby('cohort'):
        for col in ['empirical_blend']+list(GROUPS):
            if col not in z or z[col].isna().all():continue
            for side,s in z.groupby('side'):
                valid=s[s[col].notna()];key=f'{cohort}/{col}/{side}';tiers[key]=[]
                for lo,hi in [(.6,.7),(.7,.85),(.85,1.000001)]:
                    v=valid[(valid.p>=lo)&(valid.p<hi)];tiers[key].append(dict(baseline_tier=f'{lo:.2f}-{min(hi,1):.2f}',n=len(v),games=int(v.game.nunique()),dates=int(v.date.nunique()),before_mean=float(v.p.mean()) if len(v) else None,after_mean=float(v[col].mean()) if len(v) else None,hit=float(v.y.mean()) if len(v) else None))
            for stat,s in z.groupby('stat'):
                valid=s[s[col].notna()];markets[f'{cohort}/{stat}/{col}']=dict(n=len(valid),games=int(valid.game.nunique()),dates=int(valid.date.nunique()),gain=gain(valid,col),sides={side:dict(before=metrics(v,'p'),after=metrics(v,col)) for side,v in valid.groupby('side')})
        for side,s in z.groupby('side'):
            s=s.copy()
            for i,observed in enumerate(['q1','half'] if sport=='nhl' else ['q1','half','q3']):
                q=s.copy();q['phase_p']=q.cp_pred.apply(lambda c:c[i]);q['y']=(q[observed]>q.line).astype(int) if side=='over' else (q[observed]<q.line).astype(int)
                phases[f'{cohort}/{side}/{observed}']=metrics(q,'phase_p')
            if side=='under':
                q=s[s.half<s.line].copy();q['y']=1-q.y;phases[f'{cohort}/under/late_bust_given_safe_half']=metrics(q,'late_bust')
    # Fixed first OOS month, per-stat and per-side; diagnostic only, no test tuning.
    sanity=[];pseudo=features[features.cohort=='pseudo']
    for (stat,side),z in pseudo.groupby(['stat','side']):
        first=z[z.is_test].cut.min();fold=first[:7]+'-01';test=z[z.is_test & (z.cut.str[:7]==first[:7])];train=z[z.date<fold]
        if len(train)<200 or train.game.nunique()<20:continue
        assert train.date.max()<test.cut.min()
        baseline=metrics(test,'p');entry=dict(stat=stat,side=side,train_n=len(train),test_n=len(test),test_games=int(test.game.nunique()),train_max=train.date.max(),test_min=test.cut.min(),baseline_ll=baseline['ll'])
        for label,cols,shuffle in [('combined',GROUPS['combined'],False),('shuffled_labels',GROUPS['combined'],True),('drop_empirical_gap',[c for c in GROUPS['combined'] if c!='empirical_gap'],False)]:
            q,success=fit(train,test,cols,shuffle);tt=test.copy();tt['q']=q;entry[label]=dict(optimizer_success=success,ll=metrics(tt,'q')['ll'],brier=metrics(tt,'q')['brier'])
        sanity.append(entry)
    checks['sanity_fixed_first_month']=sanity
    # Fine timing distribution only for observed real model contracts, no new selector.
    real=df[df.cohort.isin(['posted_saved_model','posted_reconstructed_model'])];timings=[]
    records=panel.to_dict('records');by_stat=defaultdict(list);by_own=defaultdict(list)
    for r in records:by_stat[r['stat']].append(r);by_own[(r['player'],r['stat'])].append(r)
    for cut,rs in real.groupby('cut'):
        priors={}
        for stat,allr in by_stat.items():
            h=[r for r in allr if 0<(date.fromisoformat(cut)-date.fromisoformat(r['date'])).days<=365];priors[stat]=[h[i] for i in np.linspace(0,len(h)-1,min(len(h),256),dtype=int)] if h else []
        profiles={}
        for r in rs.to_dict('records'):
            key=(r['player'],r['stat'])
            if key not in profiles:profiles[key]=Profile(by_own[key],priors.get(r['stat'],[]),cut,2 if sport=='nhl' else 3,{'nba':12,'nhl':20,'nfl':15,'cfb':15}[sport])
            pf=profiles[key];d=pf.predict(r['line'],r['side']);t=timing_distribution(pf,r['line'],r['side'])
            if d is not None:timings.append(dict(date=r['date'],game=r['game'],player=r['player'],stat=r['stat'],line=r['line'],side=r['side'],p_full=d['empirical'],p_checkpoint=d['checkpoint'],p_late_bust_given_safe_half=d['late_bust'],timing=t))
    for name,obj in [('LEAKAGE',checks),('FIXED_TIERS',tiers),('CHECKPOINT_CALIBRATION',phases),('MARKET_RESULTS',markets),('TIMING_DISTRIBUTIONS',timings)]:
        (OUT/f'{prefix}_{name}.json').write_text(json.dumps(obj,indent=1,allow_nan=False))
    print(sport,'checks/tiers/checkpoints/market results/timing complete',len(timings),flush=True)
if __name__=='__main__':main()

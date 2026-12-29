#!/usr/bin/env python3
"""Single preregistered CBB validation. Run from repository root."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

OUT = Path('research/codex_manager/gm_calib_dec02')
EPS = 1e-6
RNG = np.random.default_rng(20261202)
KINDS = ['moneyline', 'spread', 'total']
BUCKETS = [('50-70', .5, .7), ('70-90', .7, .9), ('90-95', .9, .95)]
METHODS = ['identity', 'platt', 'blend', 'bucket_shrink']

def clip(p): return np.clip(p, EPS, 1-EPS)
def bucket(p): return np.searchsorted([.5, .7, .9, .95], p, side='right')
def wfit(p, c, y):
    d = p-c
    return float(np.clip(np.dot(d, y-c)/np.dot(d,d), 0, 1)) if np.dot(d,d) > 0 else 0.
def fit(f):
    p,c,y = (f[k].to_numpy(float) for k in ['p','close','y'])
    x = logit(clip(p))
    def objective(b):
        z = b[0]+b[1]*x
        return np.mean(np.logaddexp(0,z)-y*z)
    opt = minimize(objective, [0., 1.], method='BFGS', options={'gtol':1e-9})
    if not np.isfinite(opt.fun): raise ValueError('Platt fit failed')
    ws = [wfit(p[bucket(p)==i],c[bucket(p)==i],y[bucket(p)==i]) for i in range(5)]
    return {'platt_intercept':float(opt.x[0]), 'platt_slope':float(opt.x[1]), 'platt_optimizer_success':bool(opt.success), 'platt_optimizer_message':str(opt.message), 'blend_w':wfit(p,c,y), 'bucket_w':ws}
def predict(f, params, method):
    p,c = (f[k].to_numpy(float) for k in ['p','close'])
    if method == 'identity': q=p
    elif method == 'platt': q=expit(params['platt_intercept']+params['platt_slope']*logit(clip(p)))
    elif method == 'blend': q=c+params['blend_w']*(p-c)
    else: q=c+np.asarray(params['bucket_w'])[bucket(p)]*(p-c)
    return clip(q)
def losses(p,y): return (p-y)**2, -(y*np.log(p)+(1-y)*np.log1p(-p))
def clean(x):
    if isinstance(x, dict): return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x, list): return [clean(v) for v in x]
    if isinstance(x, (np.integer,)): return int(x)
    if isinstance(x, (np.floating,float)): return float(x) if np.isfinite(x) else None
    return x

def main():
    cols=['game_id','season','game_day','kind','p','y','market_p','selected_side']
    raw=pd.read_parquet('data/cbb/oos_contracts.parquet', columns=cols)
    initial=len(raw)
    raw=raw[raw.kind.isin(KINDS) & raw.season.isin([2024,2025,2026]) & (raw.game_day<'2026-12-01')].copy()
    for c in ['p','y','market_p']: raw=raw[np.isfinite(raw[c])]
    raw=raw[(raw.p>=0)&(raw.p<=1)&(raw.market_p>0)&(raw.market_p<1)&raw.y.isin([0.,1.])&raw.selected_side.isin(['home_or_over','away_or_under'])]
    dup=raw.duplicated(['game_id','kind'],keep=False); duplicate_rows=int(dup.sum()); raw=raw[~dup].copy()
    a=raw.copy(); b=raw.copy()
    a['side']=np.where(a.selected_side=='home_or_over','YES','NO')
    b['side']=np.where(b.selected_side=='home_or_over','NO','YES')
    for c in ['p','y','market_p']: b[c]=1-b[c]
    frame=pd.concat([a,b],ignore_index=True).rename(columns={'market_p':'close'})
    fitdata=frame[frame.season.isin([2024,2025])]
    val=frame[frame.season==2026]
    if fitdata.empty or val.empty: raise ValueError('missing fit or validation season')
    params={k:fit(fitdata[fitdata.kind==k]) for k in KINDS}
    results=[]
    for kind in KINDS:
      for side in ['YES','NO']:
       for label,lo,hi in BUCKETS:
        tr=fitdata[(fitdata.kind==kind)&(fitdata.side==side)&(fitdata.p>=lo)&(fitdata.p<hi)]
        te=val[(val.kind==kind)&(val.side==side)&(val.p>=lo)&(val.p<hi)]
        row={'market':kind,'side':side,'bucket':label,'fit_games':int(tr.game_id.nunique()),'n_games':int(te.game_id.nunique()),'n_rows':len(te),'method':None,'p_value':1.,'verdict':'NEEDS_FORWARD_DATA'}
        if len(tr)==0 or len(te)==0:
            results.append(row); continue
        fit_scores={m:float(np.mean((predict(tr,params[kind],m)-tr.y.to_numpy())**2)) for m in METHODS}
        method=min(METHODS,key=lambda m:fit_scores[m]); row.update(method=method,fit_brier=fit_scores)
        y=te.y.to_numpy(float); q=predict(te,params[kind],method); c=clip(te.close.to_numpy(float))
        b1,l1=losses(q,y); b0,l0=losses(c,y); bd=b1-b0; ld=l1-l0; gap=y-q
        price=te.close.to_numpy(float)+.01; valid=price<1; fee=.07*price*(1-price); cost=price+fee; profit=y-cost
        # Group sums so a sampled game carries every observation together.
        tmp=pd.DataFrame({'game':te.game_id.to_numpy(),'bd':bd,'ld':ld,'gap':gap,'n':1.,'profit':np.where(valid,profit,0.),'cost':np.where(valid,cost,0.)}).groupby('game',sort=True).sum()
        ar=tmp.to_numpy(); n=len(ar); boots=np.empty((2000,4))
        for i in range(2000):
            s=ar[RNG.integers(0,n,n)].sum(axis=0)
            boots[i]=[s[0]/s[3],s[1]/s[3],s[2]/s[3],s[4]/s[5] if s[5]>0 else np.nan]
        ci=lambda j: [float(x) for x in np.quantile(boots[:,j],[.025,.975])] if np.isfinite(boots[:,j]).all() else [None,None]
        pval=(1+int((boots[:,0]>=0).sum()))/2001 if bd.mean()<0 else 1.
        row.update(brier_delta=float(bd.mean()),brier_ci=ci(0),log_loss_delta=float(ld.mean()),log_loss_ci=ci(1),calibration_gap=float(gap.mean()),calibration_gap_ci=ci(2),hit_rate=float(y.mean()),mean_calibrated_p=float(q.mean()),roi=float(profit[valid].sum()/cost[valid].sum()) if valid.any() else None,roi_ci=ci(3),roi_n=int(valid.sum()),p_value=pval)
        results.append(row)
    # Holm step-down, including all 18 segments and p=1 for missing tests.
    order=sorted(range(len(results)),key=lambda i:results[i]['p_value']); previous=0.
    for rank,i in enumerate(order):
        previous=max(previous,min(1.,(len(results)-rank)*results[i]['p_value']))
        results[i]['holm_p']=previous
    for r in results:
        if r['n_games']<200 or r['method'] is None: r['verdict']='NEEDS_FORWARD_DATA'
        elif r['brier_ci'][1]<0 and abs(r['calibration_gap'])<=.04 and r['holm_p']<.05: r['verdict']='CANDIDATE'
        else: r['verdict']='NOT_CANDIDATE'
    doc={'prereg_commit':'c2ffd609c','validation_label':'EXPOSED','seed':20261202,'bootstrap_draws':2000,'input_rows':initial,'excluded_duplicate_rows':duplicate_rows,'seasons_available':sorted(map(int,raw.season.unique())),'fit_season_games':{str(s):int(fitdata[fitdata.season==s].game_id.nunique()) for s in [2024,2025]},'validation_games':int(val.game_id.nunique()),'parameters':params,'segments':results}
    (OUT/'results.json').write_text(json.dumps(clean(doc),indent=2,allow_nan=False)+'\n')
    candidates=[{'market':r['market'],'side':r['side'],'bucket':r['bucket'],'method':r['method'],'parameters':params[r['market']],'eligible_for_pool':False,'reason':'EXPOSED historical validation; prospective actual-Kalshi validation required'} for r in results if r['verdict']=='CANDIDATE']
    (OUT/'calibration_candidates.json').write_text(json.dumps(clean({'candidates':candidates}),indent=2,allow_nan=False)+'\n')
    def num(x): return '—' if x is None else f'{x:+.4f}'
    def interval(x): return '—' if x is None or x[0] is None else f'[{x[0]:+.4f}, {x[1]:+.4f}]'
    lines=['# CBB game-market calibration — 2026-12-02','',f"**EXPOSED historical validation.** {len(candidates)} of 18 segments meet the research candidate gate; none is eligible for the betting pool. Confidence in a deployable edge: low. The 2025–26 season was previously reported and is not an untouched holdout.",'','The permitted forecast files contain no 2023–24 observations: fitting used 2024–25 only. Historical model predictions and sportsbook provider-labeled de-vigged closes are reconstructed; close is only a proxy for a Kalshi ask, with no proof of executable timing, size, or actual Kalshi prices. Only main lines are evaluated, not alternate lines. YES means home/over and NO away/under by analytical convention; this is not verified ticker orientation. Spread/total push games are excluded and probabilities/returns are conditional on no push.','', 'Deltas are calibrated minus close; negative favors the selected model. CIs resample whole games (2,000 draws). Gap is hit rate minus mean calibrated probability. ROI buys every segment row at proxy close + 1 cent, with 0.07 × price × (1 − price) fee, divided by price plus fee; it is not a realized Kalshi return. Holm covers all 18 segments.','', '| Market | Side | Raw-p bucket | Games | Method | Brier Δ (95% CI) | Log-loss Δ (95% CI) | Gap | ROI | Holm p | Verdict |','|---|---|---|---:|---|---|---|---:|---:|---:|---|']
    for r in results:
        lines.append(f"| {r['market']} | {r['side']} | {r['bucket']} | {r['n_games']} | {r['method'] or '—'} | {num(r.get('brier_delta'))} {interval(r.get('brier_ci'))} | {num(r.get('log_loss_delta'))} {interval(r.get('log_loss_ci'))} | {num(r.get('calibration_gap'))} | {num(r.get('roi'))} | {r['holm_p']:.3f} | {r['verdict']} |")
    lines += ['', 'The research gate requires at least 200 games, Brier CI entirely below zero, absolute point calibration gap ≤4 percentage points, and Holm-adjusted p < 0.05. Sparse segments are NEEDS_FORWARD_DATA; failures with sufficient data are NOT_CANDIDATE. Candidate selection used fit-season Brier only, not validation outcomes. Details, gap and ROI intervals, ROI counts, fit scores and parameters are in results.json.','', 'Forward data needed: freeze each candidate method, parameters, segment, and a multiple-testing plan before games; collect at least 200 independent unique post-registration games per segment with timestamped pre-tip model forecasts, actual executable Kalshi side/strike asks and available size, fee, and official settlement. Evaluate paired Brier and log loss against those asks with whole-game intervals and corrected inference, bucket calibration and positive executable fee-adjusted ROI, handling pushes consistently. More than 200 games may be needed for power; a separate prospective decision is required before pool eligibility.']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n')
    (OUT/'RESULT.txt').write_text(f"RESULT: {len(candidates)} of 18 exposed historical CBB segments met the research candidate gate; none is eligible for the betting pool without prospective Kalshi validation.\n")
if __name__=='__main__': main()

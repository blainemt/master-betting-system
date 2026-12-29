"""Frozen NHL R2 monthly walk-forward. Development never scores later blocks."""
import os
os.environ.setdefault('OMP_NUM_THREADS','4')
os.environ.setdefault('OPENBLAS_NUM_THREADS','4')
import argparse
import hashlib
import json
import sqlite3
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import t as student_t
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor
from odds_hist.eval import SPORTS, contracts, devig, decimal
from models.projection_v4.panels import ROOT, MARKETS
from models.projection_v4.metrics import probability, loss, score, bh
from .features import load_inputs, build, allowed
from .pbp import CACHE

CANDIDATES=('B1','B2','X1','M1')
ABLATIONS=('X1_no_state','X1_no_goalie','X1_no_rink')


def joined(dev):
    """projection_v4.joined contract identity, modal selection and median prices.
    Bound query before outcomes/metrics construction in development mode.
    """
    full=next(k for k,v in SPORTS.items() if v=='nhl')
    with sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True) as db:
        rows,modal,coverage=contracts(db,ROOT/'data',full,list(MARKETS['nhl']),start='2023-07-01',end='2025-06-30' if dev else '2026-10-31',include_quotes=True)
    keys={(r['event_id'],r['market'],r['pid'],r['line']) for r in modal}
    for r in rows:
        r['modal']=(r['event_id'],r['market'],r['pid'],r['line']) in keys
        q=r.pop('quotes');r['market_p']=float(np.median([devig(v['over_price'],v['under_price']) for v in q]))
        for side in ('over','under'):r[side+'_decimal']=float(np.median([decimal(v[side+'_price']) for v in q]))
    return pd.DataFrame(rows),{k:v for k,v in coverage.items() if k not in ('unmatched','push_contracts','push_modal_references')}


def xgb():
    # A single fixed recipe; no tuning on confirmatory or holdout observations.
    return XGBRegressor(n_estimators=300,max_depth=4,learning_rate=.05,n_jobs=4,tree_method='hist',objective='count:poisson',random_state=20261021,verbosity=0)


def predict(d,cols,stat,dev):
    if dev and not d.block.isin(['training','selection']).all():raise ValueError('dev cannot fit/predict later blocks')
    d=d.copy()
    names=('B1','B2','X1')+ABLATIONS
    for name in names:d['mu_'+name]=np.nan
    abcols={
        'X1_no_state':[c for c in cols if c not in ('win_prob','total')],
        'X1_no_goalie':[c for c in cols if 'goalie' not in c],
        'X1_no_rink':[c for c in cols if c!='rink_factor']}
    for fold in sorted(d.fold.unique()):
        tr=(d.date<fold)&d["asof"].notna();va=d.fold.eq(fold)&d["asof"].notna()
        if tr.sum()<500 or not va.any():continue
        train=d.loc[tr];v=d.loc[va];x=train[cols].fillna(0).to_numpy(float);xv=v[cols].fillna(0).to_numpy(float)
        y=train[stat].to_numpy(float)
        # The preregistered B1 formula is frozen for both targets.
        d.loc[va,'mu_B1']=(v.icf_60*v.conversion*v.toi/60).clip(lower=1e-5)
        exposure=train.toi.clip(lower=1).to_numpy();target=np.log((y+.5)/exposure)
        model=make_pipeline(StandardScaler(),Ridge(alpha=100.))
        model.fit(x,target,ridge__sample_weight=exposure)
        d.loc[va,'mu_B2']=np.exp(np.clip(model.predict(xv),-12,4))*v.toi.to_numpy()
        model=xgb();model.fit(x,y);d.loc[va,'mu_X1']=model.predict(xv)
        for name,cc in abcols.items():
            model=xgb();model.fit(train[cc].fillna(0).to_numpy(float),y)
            d.loc[va,'mu_'+name]=model.predict(v[cc].fillna(0).to_numpy(float))
        print(f'{stat} {fold}: earlier training={len(train)}, predicted={len(v)}',flush=True)
    for name in names:
        d['alpha_'+name]=np.nan
        for fold in sorted(d.fold.unique()):
            tr=d.date.lt(fold)&d['mu_'+name].notna();v=d.fold.eq(fold)
            mu=d.loc[tr,'mu_'+name].to_numpy();y=d.loc[tr,stat].to_numpy()
            # Unique player-game OOF residuals, never repeated quote rows.
            alpha=max(0.,float(np.sum((y-mu)**2-mu)/max(np.sum(mu*mu),1))) if len(mu)>=100 else .1
            d.loc[v,'alpha_'+name]=alpha
    return d


def calibrate(z,dev):
    if dev and not z.block.isin(['training','selection']).all():raise ValueError('dev later-block calibration prohibited')
    names=('B1','B2','X1')+ABLATIONS
    for c in names:z[c]=np.nan
    # metrics.probability accepts scalar alpha; dispersion is constant within fold.
    for fold in sorted(z.fold.unique()):
        ix=z.fold.eq(fold)
        for c in names:z.loc[ix,c]=probability(z.loc[ix,'mu_'+c],z.loc[ix,'line'],float(z.loc[ix,'alpha_'+c].iloc[0]))
    selection=z.block.eq('selection')
    best=min(('B1','B2','X1'),key=lambda c:float(loss(z.loc[selection,'y'],z.loc[selection,c]).mean())) if selection.any() else None
    z['M1']=z.market_p
    for fold in sorted(z.fold.unique()):
        tr=z.date.lt(fold);va=z.fold.eq(fold)
        # Selection-month source choice itself uses only earlier selection rows.
        earlier=tr&selection
        source=min(('B1','B2','X1'),key=lambda c:float(loss(z.loc[earlier,'y'],z.loc[earlier,c]).mean())) if earlier.any() else 'B1'
        if z.loc[va,'block'].iloc[0] in ('confirmatory','holdout'):source=best or 'B1'
        mu=z['mu_'+source].to_numpy();alpha=z['alpha_'+source].to_numpy();sigma=np.sqrt(mu+alpha*mu*mu)
        xx=np.column_stack([logit(z.market_p.clip(1e-6,1-1e-6)),np.clip((mu-z.line)/np.maximum(sigma,.1),-10,10)])
        if tr.sum()>=200 and z.loc[tr,'y'].nunique()==2:
            fit=LogisticRegression(C=1.,max_iter=300).fit(xx[tr],z.loc[tr,'y'])
            z.loc[va,'M1']=fit.predict_proba(xx[va])[:,1]
    return z,best


def scored(d,c):
    s=score(d,c)
    if d.empty:return s
    delta=(d.y-d.market_p)**2-(d.y-d[c])**2
    daily=delta.groupby(d.date).mean();n=len(daily)
    if n>1:
        half=float(student_t.ppf(.975,n-1)*daily.std(ddof=1)/np.sqrt(n));s['brier_cluster_t_ci95']=[float(daily.mean()-half),float(daily.mean()+half)]
    return s


def save_go_bundle(frame, joined_frame, cols, stat, candidate, source, version):
    """Create an isolated versioned forward model only after the fixed GO gate.

    Training at registration uses completed observations in this run's snapshot;
    the bundle can be used only for starts after its training timestamp. Paper
    angle metadata is recorded in the result, never installed in production.
    """
    base=source if candidate=='M1' else candidate
    train=frame[frame['asof'].notna()];model=None
    if base=='B2':
        exposure=train.toi.clip(lower=1).to_numpy()
        model=make_pipeline(StandardScaler(),Ridge(alpha=100.))
        model.fit(train[cols].fillna(0).to_numpy(float),np.log((train[stat].to_numpy()+.5)/exposure),ridge__sample_weight=exposure)
    elif base=='X1':
        model=xgb();model.fit(train[cols].fillna(0).to_numpy(float),train[stat].to_numpy())
    oof=frame.dropna(subset=['mu_'+base]);mu=oof['mu_'+base].to_numpy();y=oof[stat].to_numpy()
    alpha=max(0.,float(np.sum((y-mu)**2-mu)/max(np.sum(mu*mu),1))) if len(mu)>=100 else .1
    blend=None
    if candidate=='M1':
        z=joined_frame;mu=z['mu_'+base].to_numpy();a=z['alpha_'+base].to_numpy()
        xx=np.column_stack([logit(z.market_p.clip(1e-6,1-1e-6)),np.clip((mu-z.line)/np.maximum(np.sqrt(mu+a*mu*mu),.1),-10,10)])
        blend=LogisticRegression(C=1.,max_iter=300).fit(xx,z.y)
    folder=CACHE/'versions';folder.mkdir(parents=True,exist_ok=True);path=folder/(version+'.pkl')
    bundle=dict(version=version,target=stat,candidate=candidate,source=base,feature_columns=cols,count_model=model,blend_model=blend,alpha=alpha,trained_through=train.start.max().isoformat(),baseline='icf_60 * conversion * toi / 60',pregame_goalie_assumption=True)
    # A version is immutable: subsequent research runs cannot overwrite it.
    with path.open('xb') as handle:pd.to_pickle(bundle,handle)
    return str(path.relative_to(ROOT))


def evaluate(dev=False):
    panel,games=load_inputs(dev)
    if panel.empty:return {},{'error':'No eligible raw box rows'}
    d,cols=build(panel,games)
    if dev:assert d.block.isin(['training','selection']).all()
    lines,coverage=joined(dev);results={};registration={}
    for market,stat in MARKETS['nhl'].items():
        f=predict(d,cols,stat,dev);good=f.dropna(subset=['mu_'+c for c in ('B1','B2','X1')+ABLATIONS])
        if lines.empty:z=pd.DataFrame()
        else:z=lines[lines.market.eq(market)].drop(columns=['date']).merge(good,on=['gid','pid'],validate='many_to_one')
        out={'selected_source':None,'blocks':{},'coverage':dict(player_games=len(d),predicted_player_games=len(good),matched_contracts=len(z),missing_pbp_player_games=int((~d.has_pbp).sum()),missing_shifts_player_games=int((~d.has_shifts).sum()))}
        if not z.empty:
            z,best=calibrate(z,dev);out['selected_source']=best
            if not dev:registration[market]=(f,z)
            for b in (('training','selection') if dev else ('training','selection','confirmatory','holdout')):
                v=z[z.block.eq(b)]
                out['blocks'][b]={'candidates':{c:scored(v,c) for c in CANDIDATES},'ablations':{c:scored(v,c) for c in ABLATIONS}}
        results[market]=out
    if not dev:
        tests=[(market,c,results[market]['blocks'].get('confirmatory',{}).get('candidates',{}).get(c,{})) for market in MARKETS['nhl'] for c in CANDIDATES]
        for (market,c,s),q in zip(tests,bh([s.get('p_value',1.) for _,_,s in tests])):
            s['q_value']=q;h=results[market]['blocks'].get('holdout',{}).get('candidates',{}).get(c,{})
            s['go']=bool(s.get('ci95') and s['ci95'][0]>0 and q<.05 and s.get('bets',0)>=200 and s.get('roi_ci95') and s['roi_ci95'][0]>0 and (h.get('row_weighted_lift') or 0)>0 and (h.get('roi') or 0)>0)
            if s['go']:
                version=f'nhl_r2-{market}-{c}-2026-10-21'
                f,z=registration[market]
                artifact=save_go_bundle(f,z,cols,MARKETS['nhl'][market],c,results[market]['selected_source'],version)
                s.update(version=version,paper_angle=f'paper:nhl_r2_{market}',artifact=artifact)
    return results,coverage


def table(results,dev):
    lines=['| Market | Block | Candidate | n | ΔLL (bootstrap 95% CI) | ΔBrier | Bets | ROI (95% CI) | q | Verdict |','|---|---|---|---:|---|---:|---:|---|---|---|']
    def fmt(x):
        if x is None:return 'n/a'
        if isinstance(x,list):return '['+', '.join(fmt(v) for v in x)+']'
        return f'{x:.5f}' if isinstance(x,float) else str(x)
    for mk,r in results.items():
        for b,values in r['blocks'].items():
            for c,s in values['candidates'].items():
                verdict=('GO' if s.get('go') else 'NO-GO') if b=='confirmatory' else b
                lines.append(f"| {mk} | {b} | {c} | {s['n']} | {fmt(s.get('row_weighted_lift'))} {fmt(s.get('bootstrap_ci95'))} | {fmt(s.get('brier_lift'))} | {s['bets']} | {fmt(s.get('roi'))} {fmt(s.get('roi_ci95'))} | {fmt(s.get('q_value'))} | {verdict} |")
        lines.append(f"\nM1 {mk} selection source: {r['selected_source'] or 'unavailable (no selection contracts)'}.\n")
    return '\n'.join(lines)


def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument('--dev',action='store_true');args=parser.parse_args(argv);start=time.monotonic()
    results,coverage=evaluate(args.dev);report=table(results,args.dev)
    print(('DEVELOPMENT: training/selection only\n' if args.dev else '')+report,flush=True)
    CACHE.mkdir(parents=True,exist_ok=True)
    output=dict(dev=args.dev,markets=results,coverage=coverage,seed=20261021,bootstrap_reps=5000,elapsed_seconds=time.monotonic()-start,prereg_sha256=hashlib.sha256((ROOT/'research/projection/PREREG_NHL_R2.md').read_bytes()).hexdigest(),code_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))})
    if args.dev:
        (CACHE/'dev_results.json').write_text(json.dumps(output,indent=2,allow_nan=False))
    else:
        (ROOT/'data/iteration/nhl_r2.json').write_text(json.dumps(output,indent=2,allow_nan=False))
        notes='''\n\nPositive ΔLL/Brier means improvement over median independently no-vigged book pairs. Monthly refits and dispersion/blend calibration use earlier dates only. Equal-date cluster t CIs and p values plus row-weighted 5000-replicate date-bootstrap CIs (seed 20261021) are in the JSON. BH covers exactly eight confirmatory candidate/market tests; ablations are descriptive. GO requires positive lower cluster-t LL CI bound, q<.05, >=200 bets, positive lower ROI CI bound, and positive holdout ΔLL/ROI. No production forecasts or pick logs are changed. GO creates an immutable versioned forward model bundle in the ignored projection cache and records the preregistered paper angle in JSON for forward tracking.\n\nCaveats: ESPN closing/current odds may be later than some prop snapshots; opposing and own starting goalie identities use target-box most-TOI goalies as a pregame-knowable assumption (mild leakage). Both are ablated, as is rink factor. Rows lacking PBP or shifts use available box history and missing feature values; coverage is reported in JSON. Situation-code timelines forward-hold observed codes; spans before the first known code and empty-net spans are excluded from strength rates. B1 retains the literal preregistered iCF × conversion × TOI formula for both targets. No reliable first-seen historical lineups are inferred.\n'''
        (ROOT/'research/projection/RESULTS_NHL_R2.md').write_text('# NHL R2 preregistered results\n\n'+report+notes)
    print(f'Runtime {time.monotonic()-start:.1f}s',flush=True)

if __name__=='__main__':main()

"""Weekly chronological CFB evaluation. CV selects; holdouts never tune."""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
import datetime as dt
import json
import pickle
import numpy as np
import pandas as pd
from models.v2.cfb.core import MARKETS,FEATURES,load,build
from models.v2.cfb.model import FAMILIES,fit_model,over,means,count_logscore
from models.v2.cfb.metrics import evaluate,losses
OUT=ROOT/'research/loop_runs/nflcfb_2026-10-30'
HERE=Path(__file__).parent

def fold_predictions(panel,market,families,seasons,ablate=None):
    frame=panel[(panel.market==market)&panel.y.notna()].copy()
    dates=pd.to_datetime(frame.date)
    frame['fold']=(dates-pd.to_timedelta(dates.dt.dayofweek,unit='D')).dt.strftime('%Y-%m-%d')
    output=[]
    for fold,test in frame[frame.season.isin(seasons)].groupby('fold',sort=True):
        train=frame[frame.date<fold]
        if len(train)<100 or train.event.nunique()<20:continue
        assert train.date.max()<test.date.min()
        original_prior=test.prior_mean.to_numpy().copy()
        if ablate:
            train=train.copy();test=test.copy();fill=float(train[ablate].mean())
            train[ablate]=fill;test[ablate]=fill
        fitted={f:fit_model(train,market,f) for f in set(['baseline',*families])}
        line_types={'pseudo':np.floor(original_prior)+.5,'fixed':np.repeat(MARKETS[market],len(test))}
        for line_type,lines in line_types.items():
            base=over(fitted['baseline'],test,lines)
            for fam in families:
                p=over(fitted[fam],test,lines)
                rows=test[['event','date','season','player_id','display','team','features_asof','y']].copy()
                rows['market']=market;rows['family']=fam;rows['line_type']=line_type;rows['line']=lines
                rows['y_binary']=(rows.y>lines).astype(int);rows['p_baseline']=base;rows['p']=p
                rows['mean']=means(fitted[fam],test);rows['train_max_date']=train.date.max()
                rows['count_logscore']=count_logscore(fitted[fam],test);rows['baseline_count_logscore']=count_logscore(fitted['baseline'],test)
                rows['baseline_mean']=means(fitted['baseline'],test)
                output.append(rows)
        print(market,fold,'ntrain',len(train),'ntest',len(test),'families',','.join(families),flush=True)
    return pd.concat(output,ignore_index=True) if output else pd.DataFrame()

def score(frame):
    out={}
    for (family,line_type,season),rows in frame.groupby(['family','line_type','season']):
        metrics=evaluate(rows.reset_index(drop=True))
        metrics.update(mae=float(np.abs(rows.y-rows['mean']).mean()),baseline_mae=float(np.abs(rows.y-rows.baseline_mean).mean()),count_logscore=float(rows.count_logscore.mean()),baseline_count_logscore=float(rows.baseline_count_logscore.mean()))
        out.setdefault(family,{}).setdefault(str(season),{})[line_type]=metrics
    return out

def run():
    games,players=load();games=[g for g in games if 2023<=g['season']<=2026];panel=build(games,players);panel.to_pickle(HERE/'panel.pkl')
    if panel.empty:raise SystemExit('No eligible CFB history: no artifacts written')
    assert (panel.features_asof<panel.date).all()
    results={'generated':dt.datetime.now(dt.timezone.utc).isoformat(),'league':'cfb','holdout_season':2025,'data_coverage':{'games':len(games),'player_games':len(players),'feature_rows':len(panel),'season_rows':{str(k):int(v) for k,v in panel.groupby('season').size().items()}},'markets':{}}
    predictions=[];artifacts={}
    for market in MARKETS:
        cv=fold_predictions(panel,market,FAMILIES,[2024])
        if cv.empty:
            results['markets'][market]={'chosen':'baseline','decision':'NO GO: no CV','families':{}};continue
        cvloss=cv[cv.line_type=='pseudo'].groupby('family').apply(lambda f:float(losses(f.y_binary.to_numpy(),f.p.to_numpy())[:,1].mean()),include_groups=False).to_dict()
        best=min(cvloss,key=cvloss.get)
        if cvloss['glm']<=cvloss[best]+.002:best='glm'
        if cvloss['baseline']<=cvloss[best]:best='baseline'
        # Family choice frozen before either test season is scored.
        (OUT/f'C_SELECTION_{market}.json').write_text(json.dumps({'cv_losses':cvloss,'chosen':best,'rule':'2024 only; GLM within .002; baseline if no improvement'},indent=2))
        print('SELECTED',market,best,cvloss,flush=True)
        test=fold_predictions(panel,market,[best],[2025,2026])
        if best!='baseline' and not test.empty:
            baseline_rows=test.copy();baseline_rows['family']='baseline';baseline_rows['p']=baseline_rows.p_baseline
            baseline_rows['mean']=baseline_rows.baseline_mean;baseline_rows['count_logscore']=baseline_rows.baseline_count_logscore
            test=pd.concat([test,baseline_rows],ignore_index=True)
        predictions.extend([cv,test])
        metrics=score(pd.concat([cv,test],ignore_index=True))
        testmetrics=metrics.get(best,{})
        for family,entry in metrics.items():
            entry['unconfirmed']=True
            entry['cv']=entry.get('2024',{}).get('pseudo')
            entry['holdout']=entry.get('2025',{}).get('pseudo')
            entry['oos2026']=entry.get('2026',{}).get('pseudo')
            primary=entry['holdout'] or entry['cv']
            entry['ci_vs_baseline']=primary['ll_gain'] if primary else None
            entry['calibration']=primary['More']['after']['deciles'] if primary else []
        loss_pass=all(testmetrics.get(str(s),{}).get(line,{}).get('loss_pass',False) for s in [2025,2026] for line in ['pseudo','fixed'])
        selection_pass=all(testmetrics.get(str(s),{}).get(line,{}).get(side,{}).get('top20',{}).get('gain_ci',[-1])[0]>=0 for s in [2025,2026] for line in ['pseudo','fixed'] for side in ['More','Less'])
        # Explicitly blocked unless a comparable live ECE reference can be certified.
        decision='NO GO: '+('; '.join(([] if loss_pass else ['paired loss gate fails or test coverage missing'])+([] if selection_pass else ['top20 noninferiority not established'])+['comparable current live ECE unavailable','serving-format calibration unverified']))
        train=panel[(panel.market==market)&(panel.date<'2026-10-31')&panel.y.notna()]
        artifacts[market]={'candidate':fit_model(train,market,best),'baseline':fit_model(train,market,'baseline'),'admitted':False}
        # Shuffled training labels destroy feature association; no tuning follows.
        firstdate=panel[(panel.market==market)&(panel.season==2024)].date.min()
        earlier=panel[(panel.market==market)&(panel.date<firstdate)&panel.y.notna()].copy()
        sanity={}
        if len(earlier)>=100:
            shuffled=earlier.copy();shuffled['y']=np.random.default_rng(10302026).permutation(shuffled.y.to_numpy())
            future=panel[(panel.market==market)&(panel.season==2024)].copy()
            obj=fit_model(shuffled,market,'glm');lines=np.floor(future.prior_mean.to_numpy())+.5
            p=over(obj,future,lines);yb=(future.y.to_numpy()>lines).astype(float)
            null=np.array([(earlier.y.to_numpy()>line).mean() for line in lines]);null=np.clip(null,.001,.999)
            sl=float(losses(yb,p)[:,1].mean());nl=float(losses(yb,null)[:,1].mean())
            sanity={'shuffled_ll':sl,'line_conditioned_marginal_ll':nl,'passed':sl>=nl-.01,'note':'earlier training marginal at each fixed test strike; no tuning follows'}
        ablation={}
        if cvloss['baseline']-cvloss[best]>.03 and best!='baseline':
            def importance(obj):
                if obj['family']=='ensemble':return np.mean([importance(z) for z in obj['members']],axis=0)
                estimator=obj['estimator']
                if hasattr(estimator,'steps'):estimator=estimator.steps[-1][1]
                values=np.abs(estimator.coef_) if hasattr(estimator,'coef_') else estimator.feature_importances_
                return values/max(float(np.sum(values)),1e-9)
            reference=fit_model(earlier,market,best)
            important=FEATURES[int(np.argmax(importance(reference)))]
            ab=fold_predictions(panel,market,[best],[2024],ablate=important)
            ablation={'feature':important,'ll':float(losses(ab.y_binary.to_numpy(),ab.p.to_numpy())[:,1].mean()),'note':'most important feature from pre-2024 fit replaced with each fold-training mean; original strikes unchanged; auxiliary only'}
        results['markets'][market]={'unconfirmed':True,'chosen':best,'cv_losses':cvloss,'families':metrics,'decision':decision,'loss_pass':loss_pass,'selection_pass':selection_pass,'admitted':False,'features':FEATURES,'leakage_checks':[{'name':'all feature dates strictly earlier PT dates','passed':True},{'name':'all fold training dates earlier than fold test dates','passed':True}],'shuffle':sanity,'ablation':ablation,'notes':'pseudo lines only; recorded-participation conditional; no historical posted prop edge proof'}
    if predictions:
        pd.concat(predictions,ignore_index=True).to_json(OUT/'C_PREDICTIONS.jsonl',orient='records',lines=True)
    (HERE/'artifacts').mkdir(exist_ok=True)
    with (HERE/'artifacts/models.pkl').open('wb') as f:pickle.dump(artifacts,f)
    (HERE/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False))
    print('CFB evaluation complete:',len(panel),'feature rows; NO admission without all gates',flush=True)

if __name__=='__main__':run()

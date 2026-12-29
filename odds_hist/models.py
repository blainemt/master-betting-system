"""Offline production-family refits on strictly earlier-date feature panels.
Never run predict_daily retrospectively or mutate shipped artifacts/experiments.
"""
import copy
import hashlib
import json
import os
import pickle
import sys
from collections import defaultdict
from pathlib import Path
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
os.environ.setdefault('OMP_NUM_THREADS','2')
from .eval import ROOT, STATS
from .pull import data_dir


def probability(dist,lines,mu,count):
    """Condition discrete forecasts on no push; continuous production CDFs have no atom."""
    import numpy as np
    over=dist.sf(lines,mu)
    under=1-dist.sf(np.ceil(lines)-1,mu) if count else 1-over
    return np.clip(over/np.maximum(over+under,1e-9),1e-6,1-1e-6)


def forecast(lg,rows,clues=False):
    import numpy as np
    import pandas as pd
    from scipy.special import expit,logit
    sys.path[:0]=[str(ROOT/'models/v2/market'),str(ROOT/f'models/v2/{lg}')]
    from p0 import Core, NFLCore, ResidualCore, NB2
    from models.lab.run import correction
    from models.angles.harness import feature, fit_offset, loss
    here=ROOT/f'models/v2/{lg}'
    panel=here/'artifacts/p0/features.pkl.gz'
    df=pd.read_pickle(panel)
    if clues:
        from .context import enrich
        df=enrich(df,lg)
    stamp='features_asof' if lg=='nfl' else 'asof'
    if not (df[stamp].astype(str)<df.date.astype(str)).all():
        raise ValueError('Feature panel includes non-prior data')
    gid,pid=('game_id','player_id') if lg=='nfl' else ('gid','pid')
    df['row_id']=df[gid].astype(str)+':'+df[pid].astype(str)
    selections=json.loads((here/'results.json').read_text())['markets']
    diagnostics=[];tests=[]
    for market in sorted({r['market'] for r in rows}):
        stat=STATS[lg][market]
        z=df[df.market==market].copy() if lg=='nfl' else df.copy()
        if lg!='nfl':z['y']=z['target_'+stat] if lg=='nba' else z[stat]
        z=z.set_index('row_id',drop=False)
        path=here/'artifacts/p0'/(market+'.pkl')
        saved=pickle.load(path.open('rb'))
        family=selections[market]['chosen']
        assert saved.family==family
        market_rows=[r for r in rows if r['market']==market]
        by_fold=defaultdict(list)
        for r in market_rows:
            rid=r['gid']+':'+r['pid']
            if rid not in z.index:continue
            f=z.loc[rid]
            # ESPN NBA panel is UTC-dated; require exact player/event ID, not a calendar guess.
            fold=str(f.season) if lg=='nfl' else str(f.date)[:7]
            r['feature_date']=str(f.date)
            by_fold[fold].append(r)
        scored=0;selected_lab=None
        lab_groups={
            'nba':{'role/minutes trend':['min_mean3','min_mean10'],'pace':['team_pace','opponent_pace'],'rest/back-to-back':['rest_days','back_to_back'],'travel':['travel_km','east_zones'],'opponent allowed by position':[stat+'_opp_position'] if stat!='pra' else ['points_opp_position','rebounds_opp_position','assists_opp_position']},
            'nhl':{'role/TOI trend':['toi_3','toi_10','pp_3','pp_10'],'pace':['team_sf_10','opp_sf_10'],'opponent allowed':['opp_sa_10','opp_ga_10'],'rest/back-to-back':['team_rest','team_b2b','opp_rest','opp_b2b'],'travel':['travel_km','east_zones']},
            'nfl':{'role/snap trend':['snap3','snap8'],'target share trend':['target_share3','target_share8'],'opponent allowed by position':['opp_targets_allowed','opp_yards_allowed'],'rest':['rest'],'historical weather proxy':['prior_temp','prior_wind']},
        }[lg]
        for fold,rr in sorted(by_fold.items()):
            cutoff=min(r['feature_date'] for r in rr) if lg=='nfl' else fold+'-01'
            # NFL seasons begin before Jan 1: use prior seasons, as production research does.
            tr=z[z.season<int(fold)] if lg=='nfl' else z[z.date<cutoff]
            if len(tr)<500:continue
            if not str(tr.date.max())<min(r['feature_date'] for r in rr):raise ValueError('Training leakage')
            ids=[r['gid']+':'+r['pid'] for r in rr];va=z.loc[ids].copy()
            # New instance is refit; all operational estimators/distributions are discarded.
            if isinstance(saved,NFLCore):m=NFLCore(family,market,list(saved.cols))
            else:
                train_family=family.replace('p0_glm_no_dvp','v3_glm').replace('p0_lightgbm_no_dvp','v3_lightgbm')
                klass=ResidualCore if isinstance(saved,ResidualCore) else Core
                m=klass(train_family,list(saved.cols),saved.chain,saved.count,getattr(saved,'exposure',None))
            cache=data_dir()/'raw/odds_hist/eval_cache'/lg/market
            cache.mkdir(parents=True,exist_ok=True)
            digest=hashlib.sha256((str(panel.stat().st_mtime_ns)+family+str(path.stat().st_mtime_ns)+str(tr.date.max())+str(len(tr))).encode()).hexdigest()[:16]
            cached=cache/(fold+'_'+digest+'.pkl')
            if cached.exists():m=pickle.load(cached.open('rb'))
            else:
                m.fit(tr);pickle.dump(m,cached.open('wb'))
            mu=m.mean(va)
            tm=None
            cfg_path=ROOT/'models/lab/artifacts'/(lg+'_'+market+'.json')
            selected_lab=None
            if cfg_path.exists():
                cfg=json.loads(cfg_path.read_text())
                if cfg.get('base_family')==family:
                    # Refit the selected correction recipe, never future-fitted coefficients.
                    tm=m.mean(tr)
                    delta,_=correction(tr[cfg['columns']].values,tr.y.values-tm,va[cfg['columns']].values)
                    train_delta,_=correction(tr[cfg['columns']].values,tr.y.values-tm,tr[cfg['columns']].values)
                    mu=np.maximum(.01,mu+delta)
                    tm=np.maximum(.01,tm+train_delta)
                    selected_lab=cfg.get('clues',cfg['columns'])
            lines=np.array([r['line'] for r in rr],float)
            pp=probability(m.dist,lines,mu,m.count)
            for r,p,mean in zip(rr,pp,mu):
                if not np.isfinite(p):continue
                r.update(model_p=float(np.clip(p,1e-6,1-1e-6)),model_mean=float(mean),family=family,training_cutoff=str(tr.date.max()),oos=str(z.loc[r['gid']+':'+r['pid'],'season'])>=('2025-26' if lg=='nba' else '2025'))
                scored+=1
            if not clues:continue
            if tm is None:tm=m.mean(tr)
            for clue,cols in lab_groups.items():
                if any(c not in tr for c in cols):continue
                delta,b=correction(tr[cols].values,tr.y.values-tm,va[cols].values)
                cm=np.maximum(.01,mu+delta)
                cp=probability(m.dist,lines,cm,m.count)
                for r,p in zip(rr,cp):r.setdefault('clues',{})['lab: '+clue]=float(p)
            special=('assists_p0_rate150','recent minutes x shrunk assists rate NB') if (lg,market)==('nba','player_assists') else ('sog_p0_chain','shrunk last-season rate x recent TOI NB') if (lg,market)==('nhl','player_shots_on_goal') else None
            if special:
                chain,name=special
                dist=NB2().fit(tr.y.values,np.maximum(.01,tr[chain].values))
                mean=np.maximum(.01,va[chain].values)
                over=dist.sf(lines,mean);under=1-dist.sf(np.ceil(lines)-1,mean)
                for r,p in zip(rr,over/np.maximum(over+under,1e-9)):
                    r.setdefault('clues',{})['lab: '+name]=float(np.clip(p,1e-6,1-1e-6))
            # Logistic angle tilt learns only from already observed real-line contracts.
            # One modal contract per player-game in training avoids book-strike replication.
            prior={}
            for r in market_rows:
                if r.get('model_p') is None or r['feature_date']>=cutoff:continue
                key=(r['event_id'],r['pid'])
                if key not in prior or r['books']>prior[key]['books']:prior[key]=r
            prior=list(prior.values())
            if len(prior)<100:continue
            tva=z.loc[[r['gid']+':'+r['pid'] for r in prior]]
            p=np.clip([r['model_p'] for r in prior],1e-6,1-1e-6);y=np.array([r['y'] for r in prior])
            for angle in ['rest_days','back_to_back','three_in_four','travel_distance','eastward_crossing','altitude','pace_up_down','opponent_position_defense','home_away','primetime','divisional','minutes_recent_level','target_share','snap_share_level','recent_hot_cold']:
                tx=feature(tva,angle,lg,market);vx=feature(va,angle,lg,market)
                if tx is None or vx is None or not np.isfinite(tx).all() or not np.isfinite(vx).all() or np.std(tx)<1e-8:continue
                center=np.mean(tx);scale=np.std(tx);b=fit_offset(p,y,(tx-center)/scale)
                cp=expit(logit(np.clip(pp,1e-6,1-1e-6))+b[0]+b[1]*(vx-center)/scale)
                control=fit_offset(p,y,np.zeros(len(p)))[0]
                for r,value in zip(rr,cp):
                    r.setdefault('clues',{})['angle: '+angle]=float(value)
                    r['angle_control']=float(expit(logit(r['model_p'])+control))
            print('Scored',lg,market,fold,len(rr),flush=True)
        diagnostics.append(dict(market=market,family=family,matched=len(market_rows),scored=scored,missing_or_cold_start=len(market_rows)-scored,operational_cutoff=getattr(saved,'train_max_date',None),selected_lab_recipe=selected_lab,policy='Refit selected production family and selected lab correction recipe on strictly earlier dates; all saved fitted coefficients discarded'))
    return diagnostics

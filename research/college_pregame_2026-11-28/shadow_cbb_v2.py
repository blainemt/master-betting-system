"""Reconstruct as-of v1 ratings, then apply the preregistered v2 residual ridge."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np,pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from model import apply_calibrator,gt_probability
from build_cbb_v2 import M,T
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]

def _mean(items):return float(np.mean(items)) if items else 0.
def cbb_v2_shadow(engine,games,slate,target,return_history=False):
    historical=pd.read_parquet(HERE/'cbb_v2_features.parquet')
    historical=historical[historical.day<target].sort_values(['day','game_id'])
    hist=defaultdict(list);homehist=defaultdict(list)
    for r in historical.itertuples():
        hist[r.home_id].append({'day':r.day,'margin_resid':r.margin_error,'total_resid':r.total_error})
        hist[r.away_id].append({'day':r.day,'margin_resid':-r.margin_error,'total_resid':r.total_error})
        if not r.neutral:homehist[r.home_id].append(r.margin_error)
    cal=json.loads((ROOT/'data/cbb/production_calibration.json').read_text())
    current=games[(games.season==2027)&games.final&(games.game_day<target)].copy()
    timeline=sorted(set(current.game_day)|{target});features=[];forecasts=[]
    for day in timeline:
        before=current[current.game_day<day];assert (before.game_day<day).all()
        rating=engine.fit(2027,day,before)
        today=slate if day==target else current[current.game_day==day]
        if today.empty:continue
        base=[]
        for g in today.itertuples():base.append({'game_id':int(g.game_id),**engine.predict(rating,g)})
        base=apply_calibrator(pd.DataFrame(base),cal).set_index('game_id')
        group=[]
        for g in today.itertuples():
            z=base.loc[int(g.game_id)];h=hist[g.home_id];a=hist[g.away_id];last=max((q['day'] for q in h+a),default=None)
            if last is not None and last>=day:raise ValueError('same-day CBB history')
            hr=min(30,(pd.Timestamp(day)-pd.Timestamp(h[-1]['day'])).days) if h else 7;ar=min(30,(pd.Timestamp(day)-pd.Timestamp(a[-1]['day'])).days) if a else 7
            row={'game_id':str(g.game_id),'day':day,'season':2027,'features_asof':last,'home_id':int(g.home_id),'away_id':int(g.away_id),'raw_margin_base':float(z.mean_margin),'raw_total_base':float(z.mean_total),'form3_diff':_mean([x['margin_resid'] for x in h[-3:]])-_mean([x['margin_resid'] for x in a[-3:]]),'form5_diff':_mean([x['margin_resid'] for x in h[-5:]])-_mean([x['margin_resid'] for x in a[-5:]]),'totalform3':(_mean([x['total_resid'] for x in h[-3:]])+_mean([x['total_resid'] for x in a[-3:]]))/2,'totalform5':(_mean([x['total_resid'] for x in h[-5:]])+_mean([x['total_resid'] for x in a[-5:]]))/2,'home_hfa':sum(homehist[g.home_id])/(len(homehist[g.home_id])+10),'rest_diff':hr-ar,'rest_sum':hr+ar,'neutral':int(g.neutral),'pace':float(z.predicted_tempo),'min_games':int(z.min_games)}
            if day<target:row.update({'margin_error':float(g.home_score-g.away_score-z.mean_margin),'total_error':float(g.home_score+g.away_score-z.mean_total)})
            else:row.update({'start_utc':g.start_utc.isoformat(),'home':g.home_name,'away':g.away_name,'v1_p_home_win':float(z.p_home_win)})
            group.append(row)
        if day==target:forecasts=group;continue
        for r in group:
            features.append(r);hist[r['home_id']].append({'day':day,'margin_resid':r['margin_error'],'total_resid':r['total_error']});hist[r['away_id']].append({'day':day,'margin_resid':-r['margin_error'],'total_resid':r['total_error']})
            if not r['neutral']:homehist[r['home_id']].append(r['margin_error'])
    if return_history:return features
    if not forecasts:return []
    training=pd.concat([historical,pd.DataFrame(features)],ignore_index=True);cutoff=target[:7]+'-01';training=training[training.day<cutoff];test=pd.DataFrame(forecasts)
    if len(training)<300:raise ValueError('insufficient v2 training data')
    assert training.day.max()<cutoff
    for label,cols,ycol,basecol in [('margin',M,'margin_error','raw_margin_base'),('total',T,'total_error','raw_total_base')]:
        obj=make_pipeline(StandardScaler(),Ridge(alpha=100));obj.fit(training[cols],training[ycol]);resid=training[ycol].to_numpy()-obj.predict(training[cols]);pooled=float(np.mean(resid**2));early=training.min_games.to_numpy()<5
        sd0=np.sqrt((np.square(resid[early]).sum()+100*pooled)/(early.sum()+100));sd1=np.sqrt((np.square(resid[~early]).sum()+100*pooled)/((~early).sum()+100))
        test['mean_'+label]=test[basecol]+obj.predict(test[cols]);test['sd_'+label]=np.where(test.min_games<5,sd0,sd1)
    test['p_home_win']=gt_probability(test.mean_margin,test.sd_margin,0,no_ties=True)
    return [dict(sport='cbb',game_id=int(r.game_id),start_utc=r.start_utc,home=r.home,away=r.away,features_asof=r.features_asof,mean_margin=float(r.mean_margin),sd_margin=float(r.sd_margin),mean_total=float(r.mean_total),sd_total=float(r.sd_total),p_home_win=float(r.p_home_win),v1_p_home_win=float(r.v1_p_home_win),min_prior_games=int(r.min_games),training_max_date=str(training.day.max()),model='cbb_v2_residual_ridge') for r in test.itertuples()]

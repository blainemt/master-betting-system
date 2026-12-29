"""Bounded-memory chronological CFB diagnostics; writes Q-owned outputs only."""
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import json
import datetime as dt
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from engine.matchup.cfb_granular import build,GROUPS,MARKETS
from engine.matchup.cfb_replay import snapshot
from models.v2.cfb.metrics import evaluate
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def tiers(y,p):
    out={}
    for name,lo,hi in [('60-70',.6,.7),('70-85',.7,.85),('85+',.85,1.0001)]:
        mask=(p>=lo)&(p<hi);n=int(mask.sum());out[name]=dict(n=n,mean=float(p[mask].mean()) if n else None,hit=float(y[mask].mean()) if n else None)
    return out

def score(frame):
    frame=frame.reset_index(drop=True);r=evaluate(frame)
    for side in ['More','Less']:
        y=frame.y_binary.to_numpy() if side=='More' else 1-frame.y_binary.to_numpy()
        p=frame.p.to_numpy() if side=='More' else 1-frame.p.to_numpy()
        b=frame.p_baseline.to_numpy() if side=='More' else 1-frame.p_baseline.to_numpy()
        r[side]['tiers']={'before':tiers(y,b),'after':tiers(y,p)}
    r['promotion']=False;r['decision']='NO PROMOTION: research comparator; serving parity/timing uncertified'
    return r

def fit_correction(train,test,cols,cutoff,shuffle=False):
    assert train.date.max()<cutoff and (test.date>=cutoff).all()
    scaler=StandardScaler();x=scaler.fit_transform(train[cols]);xt=scaler.transform(test[cols])
    p=np.clip(train.p.to_numpy(),.01,.99);y=train.y_binary.to_numpy().copy()
    if shuffle:np.random.default_rng(10302026).shuffle(y)
    residual=(y-p)/np.maximum(p*(1-p),.1)
    weight=np.array([2**(-(dt.date.fromisoformat(cutoff)-dt.date.fromisoformat(d)).days/180) for d in train.date])
    model=Ridge(alpha=100).fit(x,residual,sample_weight=weight)
    return np.clip(model.predict(xt),-.5,.5)

def write_real_receipt(source,scored,group,train_max):
    from zoneinfo import ZoneInfo
    pt=ZoneInfo('America/Los_Angeles')
    records=[]
    for raw,rr in zip(source.to_dict('records'),scored.to_dict('records')):
        quote_pt=dt.datetime.fromisoformat(raw['source_quote_at']).astimezone(pt).date().isoformat()
        asof=raw.get('feature_max_date',raw.get('pbp_asof',raw.get('specific_asof')))
        assert train_max<'2026-09-14'<quote_pt
        if asof is not None:assert asof<'2026-09-14'
        if raw.get('forecast_available_at'):assert dt.datetime.fromisoformat(raw['forecast_available_at'])<=dt.datetime.fromisoformat(raw['source_quote_at'])
        if raw.get('core_role_features_asof'):assert raw['core_role_features_asof']<quote_pt
        records.append(dict(event=raw['event'],date=raw['date'],player_id=raw['player_id'],strike=raw['strike'],truth=raw['truth'],actual=raw['actual'],group=group,market='player_rush_yds',source_quote_at=raw['source_quote_at'],source_quote_pt_date=quote_pt,feature_max_date=asof,snapshot_date='2026-09-14',train_max_date=train_max,forecast_available_at=raw.get('forecast_available_at'),core_role_features_asof=raw.get('core_role_features_asof'),p_baseline=rr['p_baseline'],p=rr['p'],old_research_GLM=raw['candidate'],issued_pregame=False,admitted_to_picks=False))
    (OUT/f'Q_REAL_{group}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records))

def main():
    raw=ROOT/'data/raw/cfb';games=[json.loads(s) for s in (raw/'games.jsonl').open()];players=[json.loads(s) for s in (raw/'players.jsonl').open()]
    print('building granular features',len(games),len(players),flush=True)
    features=pd.DataFrame(build(games,players));real_features=snapshot(games,players,build);del players,games
    print('feature rows',len(features),flush=True)
    assert (features.feature_max_date.dropna()<features.loc[features.feature_max_date.notna(),'date']).all()
    chosen=json.loads((ROOT/'models/v2/cfb/results.json').read_text())['markets']
    rows=[]
    with (ROOT/'research/loop_runs/nflcfb_2026-10-30/C_PREDICTIONS.jsonl').open() as f:
        for s in f:
            r=json.loads(s)
            if r['market'] in MARKETS and r['family']==chosen[r['market']]['chosen'] and r['line_type']=='pseudo':rows.append(r)
    frame=pd.DataFrame(rows).merge(features,on=['event','player_id','market','date'],validate='one_to_one');del rows
    assert (frame.train_max_date<frame.date).all() and (frame.features_asof<frame.date).all()
    dates=pd.to_datetime(frame.date);frame['fold']=(dates-pd.to_timedelta(dates.dt.dayofweek,unit='D')).dt.strftime('%Y-%m-%d')
    real=pd.read_json(ROOT/'research/loop_runs/gap_register_2026-10-30/I_CFB_POSTED_ROWS.jsonl',lines=True,dtype={'game_id':str,'player_id':str},convert_dates=False).rename(columns={'game_id':'event'})
    real=real.merge(real_features,on=['event','player_id','market','date'],validate='many_to_one')
    results={}; receipts=[];predout=OUT/'Q_PREDICTIONS.jsonl'
    with predout.open('w') as sink:
        for market,mf in frame.groupby('market'):
            for group,cols in GROUPS.items():
                collected=[]
                for fold,test in mf[mf.season.isin([2025,2026])].groupby('fold',sort=True):
                    train=mf[mf.date<fold]
                    if len(train)<200:continue
                    delta=fit_correction(train,test,cols,fold)
                    rec=test[['event','date','season','player_id','market','y_binary','feature_max_date']].copy();rec['p_baseline']=test.p.to_numpy();rec['p']=expit(logit(np.clip(test.p.to_numpy(),.001,.999))+delta);rec['train_max_date']=train.date.max();rec['group']=group
                    collected.append(rec)
                panel=pd.concat(collected,ignore_index=True)
                for season,part in panel.groupby('season'):
                    key=f'{market}/{group}/{season}/pseudo';results[key]=score(part)
                    for r in part.to_dict('records'):sink.write(json.dumps(r)+'\n')
                    print(key,results[key]['brier_gain'],flush=True)
                if market=='player_rush_yds':
                    # A single real quoted week: feature fits end strictly before its Monday.
                    cutoff='2026-09-14';train=mf[mf.date<cutoff];delta=fit_correction(train,real,cols,cutoff)
                    rr=real[['event','date','truth']].rename(columns={'truth':'y_binary'}).copy();rr['p_baseline']=real.market_p.to_numpy();rr['p']=expit(logit(rr.p_baseline.to_numpy())+.1*delta)
                    write_real_receipt(real,rr,group,train.date.max())
                    key=f'{market}/{group}/2026/real_market';results[key]=score(rr)
                    receipts.append(dict(group=group,train_max_date=train.date.max(),fold=cutoff,n=len(rr)))
                    rr['p_baseline']=real.candidate.to_numpy();key=f'{market}/{group}/2026/real_GLM';results[key]=score(rr)
            # Shuffled train outcomes: residual signal should not be interpreted as accuracy evidence.
            tr=mf[mf.date<'2026-09-14'];te=mf[(mf.date>='2026-09-14')&(mf.date<'2026-09-21')]
            delta=fit_correction(tr,te,GROUPS['ALL'],'2026-09-14',shuffle=True)
            results[market+'/shuffled_sanity']={'n':len(te),'mean_abs_correction':float(abs(delta).mean()),'note':'Shuffled residual fit is a negative control, not a tuned candidate'}
    (OUT/'Q_RESULTS.json').write_text(json.dumps(results,indent=2))
    (OUT/'Q_LEAKAGE.json').write_text(json.dumps({'feature_rows':len(features),'joined_pseudo':len(frame),'real_rows':len(real),'date_checks':'all feature/training dates strictly earlier PT','real_fits':receipts,'source_warning':'Retrospective corrected boxes and pseudo forecasts; not archived live forecasts'},indent=2))
    print('Q CFB: 5 candidate families x3 yard markets; no promotion; results saved',flush=True)
if __name__=='__main__':main()

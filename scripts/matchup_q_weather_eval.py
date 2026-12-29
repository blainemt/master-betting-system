"""Fixed-lead pregame weather diagnostics; no observed-weather replacement."""
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import json,datetime as dt
from collections import defaultdict,Counter
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from engine.matchup.cfb_weather import fixed_lead,vector,GROUPS
from scripts.matchup_q_eval import fit_correction,score,OUT,write_real_receipt

def main():
    cache=ROOT/'data/raw/matchup_q/weather';coords=json.loads((cache/'coordinates.json').read_text());locations=coords['locations'];venues=coords['venues']
    pending=defaultdict(list);excluded=Counter();grows={}
    for line in (ROOT/'data/raw/cfb/games.jsonl').open():
        g=json.loads(line)
        if not g['completed'] or g['date']<'2024-01-01':continue
        if g.get('indoor') is True:excluded['known_indoor']+=1;continue
        v=str(g['venue'].get('id',''))
        if v not in venues:excluded['missing_coordinate']+=1;continue
        kickoff=dt.datetime.fromisoformat(g['kickoff'].replace('Z','+00:00'));valid=kickoff.astimezone(dt.timezone.utc).replace(minute=0,second=0,microsecond=0)
        if valid.year not in [2024,2025,2026] or valid.date().isoformat()>'2026-10-30':continue
        index=locations.index(venues[v]);key=(valid.year,index//10)
        pending[key].append((g['event'],index%10,valid))
    for (year,batch),items in pending.items():
        path=cache/f'{year}_{batch:02d}.json'
        if not path.exists():excluded['missing_response']+=len(items);continue
        objects=json.loads(path.read_text());objects=objects if isinstance(objects,list) else [objects]
        times=[{t:i for i,t in enumerate(o.get('hourly',{}).get('time',[]))} for o in objects]
        for eid,ix,valid in items:
            o=objects[ix];hour=o.get('hourly',{});index=times[ix].get(valid.strftime('%Y-%m-%dT%H:%M'))
            if index is None:excluded['missing_hour']+=1;continue
            values=[hour.get(name,[None]*len(times[ix]))[index] for name in ['wind_speed_10m_previous_day2','temperature_2m_previous_day2','precipitation_previous_day2']]
            if any(v is None for v in values):excluded['null_forecast']+=1;continue
            available=fixed_lead(valid.isoformat())
            grows[str(eid)]=dict(event=str(eid),forecast_available_at=available,forecast_valid_at=valid.isoformat(),wind=values[0],temp=values[1],rain=values[2],grid_elevation=o.get('elevation',0))
    weather=pd.DataFrame(grows.values())
    pbp=pd.read_pickle(ROOT/'data/raw/matchup_q/pbp_features.pkl.gz')[['event','player_id','market','date','player_adot']]
    core=pd.read_pickle(ROOT/'models/v2/cfb/panel.pkl')[['event','player_id','market','date','role_share','features_asof']]
    features=core.merge(pbp,on=['event','player_id','market','date'],validate='one_to_one').merge(weather,on='event',validate='many_to_one')
    features['wind_adot']=features.wind*features.player_adot;features['wind_role']=features.wind*features.role_share;features['rain_role']=features.rain*features.role_share
    assert (features.features_asof<features.date).all()
    chosen=json.loads((ROOT/'models/v2/cfb/results.json').read_text())['markets'];rows=[]
    for s in (ROOT/'research/loop_runs/nflcfb_2026-10-30/C_PREDICTIONS.jsonl').open():
        r=json.loads(s)
        if r['market'] in ['player_rush_yds','player_pass_yds','player_reception_yds'] and r['family']==chosen[r['market']]['chosen'] and r['line_type']=='pseudo':rows.append(r)
    frame=pd.DataFrame(rows).merge(features.drop(columns='features_asof'),on=['event','player_id','market','date'],validate='one_to_one');dates=pd.to_datetime(frame.date);frame['fold']=(dates-pd.to_timedelta(dates.dt.dayofweek,unit='D')).dt.strftime('%Y-%m-%d')
    real_pbp=pd.read_pickle(ROOT/'data/raw/matchup_q/pbp_real_features.pkl.gz')[['event','player_id','market','date','player_adot','pbp_asof']]
    real_features=core.merge(real_pbp,on=['event','player_id','market','date'],validate='one_to_one').merge(weather,on='event',validate='many_to_one').rename(columns={'features_asof':'core_role_features_asof'})
    real_features['wind_adot']=real_features.wind*real_features.player_adot;real_features['wind_role']=real_features.wind*real_features.role_share;real_features['rain_role']=real_features.rain*real_features.role_share
    real=pd.read_json(ROOT/'research/loop_runs/gap_register_2026-10-30/I_CFB_POSTED_ROWS.jsonl',lines=True,dtype={'game_id':str,'player_id':str},convert_dates=False).rename(columns={'game_id':'event'}).merge(real_features,on=['event','player_id','market','date'],validate='many_to_one')
    good=[fixed_lead(r.forecast_valid_at,r.source_quote_at) is not None and r.core_role_features_asof<dt.datetime.fromisoformat(r.source_quote_at).astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat() for r in real.itertuples()];excluded['real_quote_before_forecast']=int((~np.array(good)).sum());real=real[good]
    results={}
    with (OUT/'Q_WEATHER_PREDICTIONS.jsonl').open('w') as sink:
        for market,mf in frame.groupby('market'):
            for group,cols in GROUPS.items():
                panels=[]
                for fold,test in mf[mf.season.isin([2025,2026])].groupby('fold',sort=True):
                    train=mf[mf.date<fold]
                    if len(train)<200:continue
                    delta=fit_correction(train,test,cols,fold)
                    rec=test[['event','date','season','player_id','market','y_binary','forecast_available_at','forecast_valid_at']].copy();rec['p_baseline']=test.p.to_numpy();rec['p']=expit(logit(np.clip(test.p.to_numpy(),.001,.999))+delta);rec['train_max_date']=train.date.max();rec['group']=group;panels.append(rec)
                panel=pd.concat(panels,ignore_index=True)
                for season,part in panel.groupby('season'):
                    key=f'{market}/{group}/{season}/pseudo';results[key]=score(part);print(key,results[key]['brier_gain'],flush=True)
                    for r in part.to_dict('records'):sink.write(json.dumps(r)+'\n')
                if market=='player_rush_yds' and len(real):
                    train=mf[mf.date<'2026-09-14'];delta=fit_correction(train,real,cols,'2026-09-14');rr=real[['event','date','truth']].rename(columns={'truth':'y_binary'}).copy();rr['p_baseline']=real.market_p.to_numpy();rr['p']=expit(logit(rr.p_baseline.to_numpy())+.1*delta)
                    write_real_receipt(real,rr,group,train.date.max())
                    results[f'{market}/{group}/2026/real_market']=score(rr);rr['p_baseline']=real.candidate.to_numpy();results[f'{market}/{group}/2026/real_GLM']=score(rr)
    (OUT/'Q_WEATHER_RESULTS.json').write_text(json.dumps(results,indent=2))
    (OUT/'Q_WEATHER_COVERAGE.json').write_text(json.dumps(dict(weather_games=len(weather),feature_rows=len(features),pseudo=len(frame),real=len(real),excluded=dict(excluded),timing='GFS seamless documented previous_day2 valid minus48h; retrospective fixed-lead receipt, not independent issue archive',coordinate='venue city-centroid proxy; grid elevation not exact stadium altitude'),indent=2))
    print('Q weather complete; no promotion',flush=True)
if __name__=='__main__':main()

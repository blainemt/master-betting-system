"""Lagged CFB score model; posted market is incumbent, never assumed beatable."""
from collections import defaultdict
import datetime as dt
import json
from pathlib import Path
import pickle
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from models.v2.cfb.metrics import evaluate
from models.v2.cfb.data import number,ROOT

COLS=['home_scored','home_allowed','away_scored','away_allowed','home_margin','away_margin','home_pace','away_pace','home_rest','away_rest','neutral']

def american(value):
    v=number(value)
    if v is None or v==0:return None
    return 100/(v+100) if v>0 else -v/(-v+100)

def odds(game):
    if not game.get('odds'):return {}
    item=game['odds'][0];spread=number(item.get('spread'));total=number(item.get('overUnder'))
    h=item.get('homeTeamOdds',{});a=item.get('awayTeamOdds',{})
    def close(t,key):
        return number(t.get('close',{}).get(key,{}).get('american'))
    home_line=close(h,'pointSpread')
    if home_line is None:
        home_line=number(item.get('pointSpread',{}).get('home',{}).get('close',{}).get('line'))
    if home_line is None and spread is not None:home_line=-abs(spread) if h.get('favorite') else abs(spread)
    p1=american(h.get('spreadOdds'));p2=american(a.get('spreadOdds'))
    if p1 is None:p1=american(item.get('pointSpread',{}).get('home',{}).get('close',{}).get('odds'))
    if p2 is None:p2=american(item.get('pointSpread',{}).get('away',{}).get('close',{}).get('odds'))
    po=american(item.get('overOdds'));pu=american(item.get('underOdds'))
    if po is None:po=american(item.get('total',{}).get('over',{}).get('close',{}).get('odds'))
    if pu is None:pu=american(item.get('total',{}).get('under',{}).get('close',{}).get('odds'))
    return {'home_spread':home_line,'total':total,'spread_nv':p1/(p1+p2) if p1 is not None and p2 is not None else None,'total_nv':po/(po+pu) if po is not None and pu is not None else None,'provider':item.get('provider',{}).get('name'),'timing_certified':False,'source':'ESPN cached open/close fields; capture receipt retained; historical quote issue time unavailable'}

def panel(games):
    hist=defaultdict(list);dates=defaultdict(list);rows=[]
    for g in games:dates[g['date']].append(g)
    for date,group in sorted(dates.items()):
        for g in group:
            if len(g['teams'])!=2:continue
            h=next((t for t in g['teams'] if t['home']),g['teams'][0]);a=next(t for t in g['teams'] if t['id']!=h['id'])
            row=dict(event=g['event'],date=date,season=g['season'],completed=g['completed'],neutral=int(g['neutral']),home_id=h['id'],away_id=a['id'],odds=odds(g),features_asof=None)
            for side,t in [('home',h),('away',a)]:
                hs=hist[t['id']][-10:]
                for key,default in [('scored',28),('allowed',28),('margin',0),('pace',65)]:row[side+'_'+key]=(sum(r[key] for r in hs)+3*default)/(len(hs)+3)
                row[side+'_rest']=min(60,(dt.date.fromisoformat(date)-dt.date.fromisoformat(hs[-1]['date'])).days) if hs else 7
                if hs:row['features_asof']=max(row['features_asof'] or '0000',hs[-1]['date'])
            row['margin']=(h['score']-a['score']) if g['completed'] and h['score'] is not None and a['score'] is not None else None
            row['total']=(h['score']+a['score']) if row['margin'] is not None else None
            if row['features_asof']:assert row['features_asof']<date
            rows.append(row)
        for g in group:
            if not g['completed']:continue
            for t in g['teams']:
                o=next(x for x in g['teams'] if x['id']!=t['id'])
                if t['score'] is None or o['score'] is None:continue
                plays=number(t['stats'].get('totalOffensivePlays')) or 65
                hist[t['id']].append(dict(date=date,scored=t['score'],allowed=o['score'],margin=t['score']-o['score'],pace=plays))
    return pd.DataFrame(rows)

def fit(train,target):
    obj=make_pipeline(StandardScaler(),Ridge(alpha=100));obj.fit(train[COLS],train[target])
    sd=max(1,float(np.std(train[target]-obj.predict(train[COLS]),ddof=1)))
    return {'estimator':obj,'sd':sd,'train_max_date':train.date.max(),'target':target}

def run(games):
    frame=panel(games);dates=pd.to_datetime(frame.date);frame['fold']=(dates-pd.to_timedelta(dates.dt.dayofweek,unit='D')).dt.strftime('%Y-%m-%d')
    results={};forecasts=[];artifacts={}
    for target in ['margin','total']:
        for fold,test in frame[frame.season.isin([2024,2025,2026])&frame.completed].groupby('fold',sort=True):
            train=frame[(frame.date<fold)&frame[target].notna()]
            if len(train)<100:continue
            obj=fit(train,target);mu=obj['estimator'].predict(test[COLS])
            for (_,r),mean in zip(test.iterrows(),mu):
                od=r.odds;line=-od['home_spread'] if target=='margin' and od.get('home_spread') is not None else od.get('total') if target=='total' else None
                base=od.get('spread_nv' if target=='margin' else 'total_nv')
                # Evaluate only genuine both-side prices. Push contracts are removed explicitly.
                if line is None or base is None or r[target]==line:continue
                if target=='margin' and line is not None:
                    # Home covers iff home margin > -home spread.
                    pass
                if float(line).is_integer():
                    over_mass=float(norm.sf(line+.5,loc=mean,scale=obj['sd']))
                    under_mass=float(norm.cdf(line-.5,loc=mean,scale=obj['sd']))
                    raw=over_mass/max(over_mass+under_mass,1e-12)
                else:raw=float(norm.sf(line,loc=mean,scale=obj['sd']))
                candidate=.5*base+.5*raw
                forecasts.append(dict(event=r.event,date=r.date,season=r.season,market=target,y_binary=int(r[target]>line),p=candidate,p_baseline=base,model_raw=raw,mean=mean,sd=obj['sd'],line=line,train_max_date=obj['train_max_date'],timing_certified=False))
        for season in [2024,2025,2026]:
            rs=pd.DataFrame([r for r in forecasts if r['market']==target and r['season']==season])
            results.setdefault(target,{})[str(season)]=evaluate(rs) if len(rs) else None
        train=frame[(frame.date<'2026-10-31')&frame[target].notna()]
        if len(train)>=100:artifacts[target]=fit(train,target)
    out=ROOT/'research/loop_runs/nflcfb_2026-10-30'
    (out/'C_GAME_RESULTS.json').write_text(json.dumps({'decision':'NO GO: market-only; historical quote timing uncertified','metrics':results,'n':len(forecasts)},indent=2))
    (out/'C_GAME_PREDICTIONS.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in forecasts))
    artifact_dir=Path(__file__).parent/'artifacts';artifact_dir.mkdir(exist_ok=True)
    with (artifact_dir/'games.pkl').open('wb') as f:pickle.dump(artifacts,f)
    return results

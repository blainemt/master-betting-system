import os,sys,json,gzip,math
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from matchup_o_replay import metrics,gain,OUT
from engine.matchup.nhl_o_pbp import PBPState,extract,NAMES,multiplier,market_quote
from engine import tail_runtime
import numpy as np
import pandas as pd
import pickle

def main():
    df=pd.read_json(OUT/'O_PREDICTIONS.json',convert_dates=False);df=df[df.stat=='shots_on_goal'].copy()
    model=pickle.load(open(ROOT/'models/v2/nhl/artifacts/p0/player_shots_on_goal.pkl','rb'))
    state=PBPState();dates=[];games=0;source=[]
    for p in (ROOT/'data/raw/nhl_pbp').glob('*.gz'):
        with gzip.open(p,'rt') as f:d=json.load(f)
        if d.get('gameState') not in ('OFF','FINAL'):continue
        day=datetime.fromisoformat(d['startTimeUTC'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        if day>='2026-10-30':continue
        source.append((day,p))
    for day,p in sorted(source):
        with gzip.open(p,'rt') as f:d=json.load(f)
        state.add(day,extract(d));dates.append(day);games+=1
    for i,r in df.iterrows():
        f=state.features(int(r.pid),r.position,r.opp,r.feature_cut);assert f['asof']<r.feature_cut
        df.loc[i,'pbp_asof']=f['asof']
        for name in NAMES:
            mu=r.mu_candidate*multiplier(f,name,force=True)
            strike=r.line if r.side=='over' else math.ceil(r.line)-1
            p=float(model.dist.sf(np.array([strike]),np.array([mu]))[0]);p=p if r.side=='over' else 1-p
            df.loc[i,name]=tail_runtime.adjust('nhl','player_shots_on_goal',r.side,p,market_quote(r.nv))['prob']
    results={}
    for name in NAMES:
        a=df[abs(df[name]-df.incumbent)>1e-10];res={}
        for side,z in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]:res[side]=dict(before=metrics(z,'incumbent'),after=metrics(z,name),gain=gain(z,name))
        res['decision']='NOT PROMOTED: exploratory second-family replay; recent PBP stale'
        results[name]=res;print(name,len(a),res['pooled']['gain'],flush=True)
    (OUT/'O_PBP_RESULTS.json').write_text(json.dumps(dict(candidates=results,source_games=games,source_min=min(dates),source_max=max(dates),rows=len(df)),indent=2,default=lambda x:int(x)))
    df.to_json(OUT/'O_PBP_PREDICTIONS.json',orient='records',indent=1)
if __name__=='__main__':main()

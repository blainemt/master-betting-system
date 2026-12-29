import json,hashlib,sys
from pathlib import Path
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
p=json.loads((R/'data/engine/alt_ladder_v1.json').read_text());x=pd.read_parquet(O/'joined.parquet');v=x[(x.date=='2026-11-30')&(x.horizon==60)&x.y.isin([0,1])];assert len(v)>0
f=pd.to_datetime(v.fetched_at,utc=True,format="ISO8601");s=pd.to_datetime(v.start_utc,utc=True,format="ISO8601");assert (f<=s-pd.Timedelta(minutes=60)).all();assert v[['gid','ticker','side']].duplicated().sum()==0
for r in v.itertuples():assert abs(cal_prob(r.p,r.ask,r.sport,'GAME:'+r.market,p)-r.ask)<1e-12
op=v.pivot_table(index=['sport','gid','ticker'],columns='side',values='y',aggfunc='first').dropna();assert ((op['yes']+op['no'])==1).all()
t=json.load(open(O/'ticket_results.json'));assert t['unique_sides']==len(t['graded'])==44;assert len({(r['ticker']) for r in t['graded']})==44
z=json.load(open(O/'frozen_refits.json'));a=json.load(open(O/'analysis_results.json'));assert z['fits']['nba|SPREAD']['w']==a['fits']['nba|SPREAD']['w'];assert z['fits']['nhl|TOTAL']['w']==a['fits']['nhl|TOTAL']['w'];e=json.load(open(O/'experiment_results.json'));assert e['status']=='complete_exposed' and e['out_of_sample']['games']==len(pd.read_csv(O/'experiment_predictions.csv'));assert e['out_of_sample']['first']>e['priced_dates'][len(e['priced_dates'])//2-1]
print(json.dumps({'recorder_sides_verified':len(v),'opposite_binary_pairs':len(op),'timing_checks':'pass','production_game_equals_ask':'pass','unique_ticket_sides':'pass','frozen_fit_crosscheck':'pass','experiment_chronology':'pass','joined_sha256':hashlib.sha256((O/'joined.parquet').read_bytes()).hexdigest()},indent=2))

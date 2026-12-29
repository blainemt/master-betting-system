import importlib.util
from pathlib import Path
import pandas as pd

spec=importlib.util.spec_from_file_location('study',Path(__file__).parent/'score.py');study=importlib.util.module_from_spec(spec);spec.loader.exec_module(study)

def test_same_day_outcomes_do_not_change_features():
    df=pd.DataFrame([
        dict(gid='1',date='2024-01-01',season=2023,team='A',opp='B',home=1,neutral=0,pts=100,opp_pts=90,rest_days=2,b2b=0,travel_miles=0,poss=100),
        dict(gid='1',date='2024-01-01',season=2023,team='B',opp='A',home=0,neutral=0,pts=90,opp_pts=100,rest_days=2,b2b=0,travel_miles=0,poss=100),
        dict(gid='2',date='2024-01-02',season=2023,team='A',opp='B',home=1,neutral=0,pts=110,opp_pts=100,rest_days=0,b2b=1,travel_miles=0,poss=100),
        dict(gid='2',date='2024-01-02',season=2023,team='B',opp='A',home=0,neutral=0,pts=100,opp_pts=110,rest_days=0,b2b=1,travel_miles=0,poss=100),
        dict(gid='3',date='2024-01-03',season=2023,team='A',opp='B',home=1,neutral=0,pts=101,opp_pts=100,rest_days=0,b2b=1,travel_miles=0,poss=100),
        dict(gid='3',date='2024-01-03',season=2023,team='B',opp='A',home=0,neutral=0,pts=100,opp_pts=101,rest_days=0,b2b=1,travel_miles=0,poss=100),
    ])
    first=study.make_features(df); altered=df.copy();mask=altered.gid.eq('2');altered.loc[mask,['pts','opp_pts']]=altered.loc[mask,['opp_pts','pts']].to_numpy();altered.loc[mask,'poss']=80
    second=study.make_features(altered)
    assert first[1]['x']==second[1]['x']
    assert first[2]['x']!=second[2]['x']
    assert first[0]['x'][-2:]==[0,0]

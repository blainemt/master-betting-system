import importlib.util
from pathlib import Path
import pandas as pd

spec=importlib.util.spec_from_file_location('study',Path(__file__).parent/'score.py');study=importlib.util.module_from_spec(spec);spec.loader.exec_module(study)

def test_opponent_adjusted_form_is_date_isolated():
    records=[]
    for gid,date,h,a,hpts,apts in [('1','2024-01-01','A','B',100,90),('2','2024-01-02','A','B',110,100),('3','2024-01-03','A','B',101,100)]:
        for team,opp,home,pts,opp_pts in [(h,a,1,hpts,apts),(a,h,0,apts,hpts)]:
            records.append(dict(gid=gid,date=date,season=2023,team=team,opp=opp,home=home,neutral=0,pts=pts,opp_pts=opp_pts,rest_days=2,b2b=0,travel_miles=0))
    df=pd.DataFrame(records); original=study.make_features(df)
    altered=df.copy();mask=altered.gid.eq('2');altered.loc[mask,['pts','opp_pts']]=altered.loc[mask,['opp_pts','pts']].to_numpy()
    changed=study.make_features(altered)
    assert original[1]['x']==changed[1]['x']
    assert original[2]['x'][-1]!=changed[2]['x'][-1]
    assert original[0]['x'][-1]==0

import importlib.util
from pathlib import Path
import pandas as pd
spec=importlib.util.spec_from_file_location('score',Path(__file__).with_name('score.py'))
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)

def test_direction_and_date_isolation():
    data=[('1','2009-01-01','LAL','BOS',100,90),('2','2009-01-02','BOS','LAL',98,92),('3','2009-01-03','LAL','BOS',95,90)]
    df=pd.DataFrame(data,columns=['game_id','date','home','away','home_pts','away_pts']);df['season']=2009;df['type']='Regular season';df['neutral']=0
    rows=s.make_features(df)
    assert rows[1]['x'][12]>0 and rows[1]['x'][13]>0
    assert rows[1]['x'][14]>0 and rows[1]['x'][15]>0
    assert rows[2]['x'][12]<0 and rows[2]['x'][13]<0
    changed=df.copy();changed.loc[1,['home_pts','away_pts']]=[70,120]
    other=s.make_features(changed)
    assert rows[1]['x']==other[1]['x'] and rows[1]['elo']==other[1]['elo']
    assert rows[2]['x']!=other[2]['x']

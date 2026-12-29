import importlib.util
from pathlib import Path
import pandas as pd
s=importlib.util.spec_from_file_location('score',Path(__file__).with_name('score.py'))
m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
def test_current_game_outcome_cannot_change_same_day_features():
    games=[('a','2017-10-01',2018,0,'BOS','NYK',110,100),('b','2017-10-02',2018,0,'LAL','BOS',101,99),('c','2017-10-03',2018,0,'NYK','LAL',103,102)]
    df=pd.DataFrame(games,columns=['game_id','date','season','neutral','home','away','home_pts','away_pts']); df['type']='Regular season'
    before=m.features(df); changed=df.copy(); changed.loc[1,'home_pts']=90; after=m.features(changed)
    assert before[1]['x']==after[1]['x'] and before[1]['elo']==after[1]['elo']
    assert before[2]['x']!=after[2]['x']

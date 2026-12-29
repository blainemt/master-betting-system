import importlib.util
from pathlib import Path
import pandas as pd
s=importlib.util.spec_from_file_location('features',Path(__file__).with_name('features.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def test_same_date_and_future_state():
 games=[('a','2012-10-30',2013,0,'BOS','NYK',110,100),('b','2012-10-31',2013,0,'LAL','BOS',101,99),('c','2012-11-01',2013,0,'NYK','LAL',103,102)]
 df=pd.DataFrame(games,columns=['game_id','date','season','neutral','home','away','home_pts','away_pts']);df['type']='Regular season'
 before=m.make_features(df);changed=df.copy();changed.loc[1,'home_pts']=90;after=m.make_features(changed)
 assert before[1]['x']==after[1]['x'] and before[1]['elo']==after[1]['elo']
 assert before[2]['x']!=after[2]['x']

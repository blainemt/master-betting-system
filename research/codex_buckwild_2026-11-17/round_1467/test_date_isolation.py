"""Changing today's result cannot affect today, only later pregame states."""
import importlib.util
from pathlib import Path
import pandas as pd
spec=importlib.util.spec_from_file_location('score',Path(__file__).with_name('score.py'))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

def test_date_isolation():
 data=[('a','2022-10-01',2023,0,'BOS','NYK',110,100),('b','2022-10-01',2023,0,'LAL','MIA',98,99),('c','2022-10-03',2023,0,'BOS','MIA',105,100)]
 df=pd.DataFrame(data,columns=['game_id','date','season','neutral','home','away','home_pts','away_pts']);df['type']='Regular season'
 first=m.features(df); alt=df.copy();alt.loc[0,'home_pts']=80; second=m.features(alt)
 assert first[0]['x']==second[0]['x'] and first[0]['elo']==second[0]['elo']
 assert first[1]['x']==second[1]['x'] and first[1]['elo']==second[1]['elo']
 assert first[2]['x']!=second[2]['x'] and first[2]['elo']!=second[2]['elo']

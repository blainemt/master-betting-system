import importlib.util
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent
s=importlib.util.spec_from_file_location('score',D/'score.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

def test_prices_normalize_and_orientation():
 assert abs(m.fair(-110,-110)-.5)<1e-12
 assert abs(m.fair(-200,1000)-((2/3)/((2/3)+(1/11))))<1e-12
 assert m.fair(-200,150)>.5

def test_date_batched_features_do_not_see_same_date_result():
 rows=[('a','2007-11-01',2008,0,'BOS','NYK',110,100),('b','2007-11-02',2008,0,'LAL','BOS',101,99),('c','2007-11-02',2008,0,'BOS','NYK',90,91),('d','2007-11-03',2008,0,'NYK','LAL',103,102)]
 df=pd.DataFrame(rows,columns=['game_id','date','season','neutral','home','away','home_pts','away_pts']);df['type']='Regular season'
 before=m.feat.make_features(df);changed=df.copy();changed.loc[1,'home_pts']=90;after=m.feat.make_features(changed)
 assert before[1]['x']==after[1]['x'] and before[2]['x']==after[2]['x']
 assert before[1]['elo']==after[1]['elo'] and before[2]['elo']==after[2]['elo']
 assert before[3]['x']!=after[3]['x']

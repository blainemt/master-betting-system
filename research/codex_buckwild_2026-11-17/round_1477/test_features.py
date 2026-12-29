import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r1477',D/'score.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_team_direction_and_date_isolation():
 rows=[('a','2007-11-01',2008,0,'BOS','NYK',110,90),('b','2007-11-02',2008,0,'BOS','LAL',101,99),('c','2007-11-02',2008,0,'NYK','BOS',90,91),('d','2007-11-03',2008,0,'NYK','LAL',103,102)]
 df=pd.DataFrame(rows,columns=['game_id','date','season','neutral','home','away','home_pts','away_pts']);df['type']='Regular season'
 before=m.features(df);changed=df.copy();changed.loc[1,'home_pts']=90;after=m.features(changed)
 assert np.isclose(before[1]['x'][-2],10/6)
 assert np.isclose(before[1]['x'][-1],-10/6)
 assert before[1]['x']==after[1]['x'] and before[2]['x']==after[2]['x']
 assert before[3]['x']!=after[3]['x']

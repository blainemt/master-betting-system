import importlib.util
from pathlib import Path
import pandas as pd
s=importlib.util.spec_from_file_location('score',Path(__file__).with_name('score.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def test_date_isolation_and_travel_interaction():
    games=[('a','2022-10-01',2023,0,'BOS','NYK',110,100),('b','2022-10-02',2023,0,'LAL','BOS',101,99),('c','2022-10-03',2023,0,'NYK','LAL',103,102)]
    df=pd.DataFrame(games,columns=['game_id','date','season','neutral','home','away','home_pts','away_pts']);df['type']='Regular season'
    rows=m.make_features(df);changed=df.copy();changed.loc[1,'home_pts']=90;other=m.make_features(changed)
    assert rows[1]['x']==other[1]['x']
    assert rows[2]['x']!=other[2]['x']
    x=rows[1]['x'];assert x[5]==1 and x[7]>2 and x[13]==x[5]*x[7]
    assert x[4]==0 and x[12]==0

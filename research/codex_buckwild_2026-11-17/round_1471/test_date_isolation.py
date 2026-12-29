import importlib.util
from pathlib import Path
import pandas as pd
spec=importlib.util.spec_from_file_location('score',Path(__file__).with_name('score.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def test_date_batch_and_neutral_update():
    data=[('a','2016-10-01',2017,0,'BOS','NYK',110,100),('b','2016-10-01',2017,0,'LAL','MIA',98,99),('n','2016-10-02',2017,1,'BOS','LAL',95,100),('c','2016-10-03',2017,0,'BOS','MIA',105,100)]
    df=pd.DataFrame(data,columns=['game_id','date','season','neutral','home','away','home_pts','away_pts']);df['type']='Regular season'
    old=m.make_features(df);changed=df.copy();changed.loc[0,'home_pts']=80;new=m.make_features(changed)
    assert len(old)==len(new)==3
    assert old[0]['x']==new[0]['x'] and old[1]['x']==new[1]['x']
    assert old[2]['x'][-1]!=new[2]['x'][-1]
    changed=df.copy();changed.loc[2,'home_pts']=110;new=m.make_features(changed)
    assert old[1]['x']==new[1]['x'] and old[2]['x'][-1]!=new[2]['x'][-1]

import importlib.util
from pathlib import Path
import pandas as pd
spec=importlib.util.spec_from_file_location('r1478',Path(__file__).with_name('score.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def test_replication_and_date_isolation():
    assert m.alt.altitude_transition('BOS','DEN')==1
    assert m.alt.altitude_transition('DEN','UTA')==0
    assert m.alt.altitude_transition(None,'DEN')==0
    rows=[('1','2008-11-01','BOS','LAL',110,99),('2','2008-11-02','DEN','LAL',105,100),('3','2008-11-02','UTA','BOS',101,96),('4','2008-11-03','BOS','DEN',100,99)]
    f=pd.DataFrame(rows,columns=['game_id','date','home','away','home_pts','away_pts']); f['neutral']=0; f['season']=2009;f['type']='Regular season'
    a=m.altitude_features(f,m.alt.old.make_features);b=m.alt.make_features(f)
    assert [r['x'] for r in a]==[r['x'] for r in b]
    changed=f.copy();changed.loc[changed.game_id=='2',['home_pts','away_pts']]=[80,120]
    c=m.altitude_features(changed,m.alt.old.make_features)
    assert [r['x'] for r in a if r['date']=='2008-11-02']==[r['x'] for r in c if r['date']=='2008-11-02']
    assert [r['x'] for r in a if r['date']=='2008-11-03']!=[r['x'] for r in c if r['date']=='2008-11-03']
    assert next(r for r in a if r['gid']=='2')['x'][-4:]==[0,1,0,1]

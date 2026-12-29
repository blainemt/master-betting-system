import importlib.util
from pathlib import Path
import pandas as pd
spec=importlib.util.spec_from_file_location('score',Path(__file__).with_name('score.py'))
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)

def test_altitude_and_date_isolation():
    assert s.altitude_transition('BOS','DEN')==1
    assert s.altitude_transition('DEN','UTA')==0
    assert s.altitude_transition(None,'DEN')==0
    assert s.altitude_transition('BOS',None)==0
    frame=pd.DataFrame([
        dict(game_id='1',date='2008-11-01',season=2009,type='Regular season',neutral=0,home='BOS',away='LAL',home_pts=110,away_pts=99),
        dict(game_id='2',date='2008-11-02',season=2009,type='Regular season',neutral=0,home='DEN',away='LAL',home_pts=105,away_pts=100),
        dict(game_id='3',date='2008-11-02',season=2009,type='Regular season',neutral=0,home='UTA',away='BOS',home_pts=101,away_pts=96),
        dict(game_id='4',date='2008-11-03',season=2009,type='Regular season',neutral=0,home='BOS',away='DEN',home_pts=100,away_pts=99)])
    before=s.make_features(frame); changed=frame.copy();changed.loc[changed.game_id=='2',['home_pts','away_pts']]=[80,120]
    after=s.make_features(changed)
    assert [r['x'] for r in before if r['date']=='2008-11-02']==[r['x'] for r in after if r['date']=='2008-11-02']
    assert [r['x'] for r in before if r['date']=='2008-11-03']!=[r['x'] for r in after if r['date']=='2008-11-03']
    second=next(r for r in before if r['gid']=='2');assert second['x'][-4:]==[0,1,0,1]

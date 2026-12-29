from datetime import date
import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def test_same_day_no_leak_and_joint_formula():
    rows=[(date(2022,1,1),'2021-22',1,0),(date(2023,8,1),'2023-24',1,1),(date(2023,8,1),'2023-24',0,0),(date(2023,8,2),'2023-24',1,1)]
    out,skipped=s.predict(rows,minimum=1)
    assert not skipped and out[0][5:]==out[1][5:]
    assert out[0][5]==pytest.approx(11/21)
    assert out[0][6]==pytest.approx(10/21)
    assert out[0][8]==pytest.approx(40*(11/21)*(10/21)/41)
    assert out[2][8]!=out[0][8]

def test_schedule_and_invalid_half():
    teams=[f't{i}' for i in range(18)]
    games=[{'team1':h,'team2':a,'date':'2021-08-01','score':{'ht':[0,0],'ft':[1,0]}} for h in teams for a in teams if h!=a]
    rows,info=s.validate({'matches':games},'2021-22')
    assert len(rows)==306 and rows[0][2:]==(0,1) and info['excluded']==0
    games[0]['score']['ht']=[2,0]
    with pytest.raises(ValueError,match='halftime'): s.validate({'matches':games},'2021-22')

def test_score_equal_forecasts_and_holm():
    rows=[('2023-08-01','2023-24',i%2,i%2,i%2,.5,.5,.5,.5) for i in range(100)]
    result=s.score(rows)
    assert result['events']==50
    assert all(m['difference']==0 and m['holm_p']==1 for m in result['metrics'])

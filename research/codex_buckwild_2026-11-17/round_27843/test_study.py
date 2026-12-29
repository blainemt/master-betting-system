import math
import pytest
import study

def test_probability_and_decay():
    assert abs(study.prob(2) - (1-3*math.exp(-2)))<1e-12
    a,b=study.means([0,0,0,0,5])
    assert a==1 and b>a

def test_same_date_excluded():
    rows=[]
    for i in range(5): rows.append(dict(id=str(i),season=2018,date=f'2018-01-0{i+1}',home='a',away='b',hg=1,ag=0))
    rows += [dict(id='x',season=2019,date='2019-01-01',home='a',away='b',hg=9,ag=0),dict(id='y',season=2019,date='2019-01-01',home='a',away='c',hg=0,ag=0)]
    out=study.predict(rows)
    assert len(out)==2 and out[0][2:4]==out[1][2:4]

def test_incomplete_schedule_fails():
    with pytest.raises(ValueError,match='incomplete'): study.validate([])

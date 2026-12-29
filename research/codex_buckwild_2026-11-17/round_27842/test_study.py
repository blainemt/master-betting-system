import importlib.util
from pathlib import Path
import math
import pytest

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def row(i,day,season,h,a,goals):
    return {'id':str(i),'date':day,'season':season,'home':h,'away':a,'goals':goals}

def test_distribution():
    p,q=s.tails(2.)
    assert p == pytest.approx(1-math.exp(-2)*5)
    assert 0<q<1 and s.tails(0.)==(0.,0.)

def test_same_day_isolation():
    history=[row(i,f'2022-01-{i+1:02d}',2022,'a','b',2) for i in range(5)]
    target=[row(10,'2023-01-01',2023,'a','b',0),row(11,'2023-01-01',2023,'a','b',9)]
    x=s.predict(history+target)
    assert len(x)==2 and x[0][2:4]==x[1][2:4]
    assert x[0][4]==0 and x[1][4]==1

def test_integrity():
    with pytest.raises(ValueError,match='duplicate'):
        s.validate_schedule([row(1,'2023-01-01',2023,'a','b',2)]*2)
    with pytest.raises(ValueError,match='incomplete'):
        s.validate_schedule([row(1,'2023-01-01',2023,'a','b',2)])
    with pytest.raises(ValueError,match='unexpected league'):
        s.parse_event({'season':{'year':2023,'slug':'cup'}})

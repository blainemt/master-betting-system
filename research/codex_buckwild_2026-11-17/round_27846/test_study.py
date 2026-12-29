import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def test_covariance_and_bounds():
    assert abs(s.joint(.5,.5,[(1,1)]*50+[(0,0)]*50)-.375)<1e-12
    assert abs(s.joint(.95,.1,[(1,1)]*50+[(0,0)]*50)-.1)<1e-12
    assert abs(s.joint(.95,.95,[(1,0)]*50+[(0,1)]*50)-.9)<1e-12

def test_same_day_isolation_and_current_outcome():
    rows=[]
    for i in range(100):
        rows.append(dict(id=str(i),season=2018,date=f'2018-{1+i//28:02d}-{1+i%28:02d}',home='a',away='b',hg=1,ag=1))
    rows.extend([dict(id='x',season=2019,date='2019-01-01',home='a',away='b',hg=1,ag=0),dict(id='y',season=2019,date='2019-01-01',home='a',away='b',hg=0,ag=1)])
    out=s.predict(rows)
    assert len(out)==2 and out[0][2:4]==out[1][2:4]
    rows[-2]['hg']=0
    changed=s.predict(rows)
    assert out[0][2:4]==changed[0][2:4] and out[1][2:4]==changed[1][2:4]

def test_schedule_rejects_incomplete():
    try: s.prior.validate([])
    except ValueError: pass
    else: raise AssertionError('incomplete source passed')

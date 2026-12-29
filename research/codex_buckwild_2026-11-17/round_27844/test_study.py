import importlib.util
import math
from pathlib import Path

spec = importlib.util.spec_from_file_location('study27844', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

def test_same_day_exclusion_and_season_reset():
    rows = [dict(id=str(i), season=2023, date=f'2023-08-{i+1:02}', home='a', away='b', hg=1, ag=1) for i in range(5)]
    rows += [dict(id='x', season=2023, date='2023-08-06', home='a', away='b', hg=1, ag=0), dict(id='y', season=2023, date='2023-08-06', home='c', away='b', hg=0, ag=1), dict(id='z', season=2024, date='2024-08-01', home='a', away='b', hg=1, ag=1)]
    out = s.predict(rows)
    assert [r[0] for r in out] == ['x', 'y']
    assert all(abs(r[2]-(1-math.exp(-1))) < 1e-12 and abs(r[3]-(1-math.exp(-1))) < 1e-12 for r in out)

def test_last_five_differs_from_season():
    rows = [dict(id=str(i), season=2023, date=f'2023-08-{i+1:02}', home='a', away='b', hg=0, ag=int(i>=5)) for i in range(10)]
    rows.append(dict(id='target', season=2023, date='2023-08-11', home='a', away='b', hg=0, ag=0))
    result = s.predict(rows)[-1]
    assert abs(result[2]-(1-math.exp(-.5))) < 1e-12
    assert abs(result[3]-(1-math.exp(-1))) < 1e-12

def test_schedule_rejects_incomplete():
    try: s.prior['validate_schedule']([])
    except ValueError: pass
    else: raise AssertionError('incomplete schedule accepted')

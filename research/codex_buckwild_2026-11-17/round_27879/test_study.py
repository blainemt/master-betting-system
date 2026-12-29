import importlib.util
import math
from datetime import date, timedelta
from pathlib import Path

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_congestion_boundary_and_date_isolation():
    # Two earlier league matches in seven days mark the third game as congested.
    d = date(2023, 8, 10)
    rows = [(d-timedelta(days=8),'2022-23','A','B',1,0),
            (d-timedelta(days=7),'2022-23','A','B',1,2),
            (d-timedelta(days=1),'2022-23','A','B',2,2),
            (d,'2023-24','A','B',5,0),
            (d,'2023-24','A','B',0,0)]
    out, excluded = study.forecasts(rows, min_prior=0)
    assert len(out) == 2 and excluded == {'no_prior_team':0,'warmup_count':0}
    assert out[0][3:] == out[1][3:] and out[0][-1] == 1
    rows[1] = (d-timedelta(days=8),'2022-23','A','B',1,2)
    out, _ = study.forecasts(rows, min_prior=0)
    assert out[0][-1] == 0


def test_missing_prior_and_eligible_training_cutoff():
    d = date(2023, 8, 10)
    rows = [(d-timedelta(days=10),'2022-23','A','B',0,0),
            (d-timedelta(days=9),'2022-23','A','B',1,0),
            (d,'2023-24','A','C',1,1), (d,'2023-24','A','B',3,0)]
    out, excluded = study.forecasts(rows, min_prior=2)
    assert not out and excluded == {'no_prior_team':1,'warmup_count':1}
    out, _ = study.forecasts(rows, min_prior=1)
    assert len(out) == 1 and math.isclose(out[0][3],20/41)


def test_metrics_and_holm():
    rows = [('2023-08-01','2023-24',0,.2,.3,0),('2024-08-01','2024-25',1,.5,.6,1)]
    result = study.calculate(rows)
    assert result['n']==2 and result['hits']==1 and result['groups']['1']['n']==1
    assert math.isclose(result['metrics'][0]['baseline'], .145)
    assert all(0 <= m['holm_p'] <= 1 and math.isfinite(m['difference']) for m in result['metrics'])

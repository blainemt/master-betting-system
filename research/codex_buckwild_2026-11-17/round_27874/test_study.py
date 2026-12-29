import importlib.util
import math
from datetime import date, timedelta
from pathlib import Path

spec = importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_probabilities_against_negative_binomial_enumeration():
    for mean in (.05, 1., 2.5, 5.):
        baseline, candidate = study.probabilities(mean)
        r = 1/.15
        q = r/(r+mean)
        mass = [q**r]
        for k in range(1,150):
            mass.append(mass[-1]*(r+k-1)*(1-q)/k)
        assert abs(candidate-sum(mass[2:])) < 1e-12
        assert abs(baseline-(1-math.exp(-mean)*(1+mean))) < 1e-12


def test_same_date_outcomes_do_not_feed_forecasts():
    rows=[]
    for i in range(6):
        rows.append((date(2022,1,1)+timedelta(days=i),'2021-22','A','B',1,2))
    rows += [(date(2023,8,1),'2023-24','A','B',9,0), (date(2023,8,1),'2023-24','A','C',1,0)]
    out, excluded = study.forecasts(rows)
    assert excluded == 0 and len(out) == 2
    assert out[0][3:] == out[1][3:] == study.probabilities(1.)


def test_scores_and_holm_are_finite():
    rows=[('2023-08-01','2023-24',0,.2,.3),('2024-08-01','2024-25',1,.5,.6)]
    result=study.calculate(rows)
    assert result['n']==2 and result['hits']==1
    assert math.isclose(result['metrics'][0]['baseline'], .145)
    assert all(0 <= x['holm_p'] <= 1 and math.isfinite(x['difference']) for x in result['metrics'])

from datetime import date, timedelta
import pytest
from study import probabilities, predict, score


def test_fixed_equation_and_frechet_bounds():
    p, q = probabilities([2]*5, [0]*5)
    assert p == pytest.approx(6/49)
    assert q == pytest.approx(p*(1+.5*(1-6/7)*(1-1/7)))
    assert max(0, 6/7+1/7-1) <= q <= min(6/7, 1/7)


def test_history_excludes_prior_day_and_same_day():
    start = date(2021, 1, 1)
    rows = [dict(id=str(i), season=2020, day=start+timedelta(days=i*3), home='a', away='b', hg=2, ag=0) for i in range(5)]
    target = dict(id='t', season=2021, day=start+timedelta(days=13), home='a', away='b', hg=2, ag=2)
    assert predict(rows+[target]) == []
    target['day'] += timedelta(days=1)
    first = predict(rows+[target])[0]
    same_day = dict(id='x', season=2021, day=target['day'], home='a', away='b', hg=0, ag=9)
    second = predict(rows+[same_day,target])
    assert second[1][2:4] == first[2:4]
    assert first[-1] == 1


def test_score_holm_and_duplicate_guard():
    rows = [(str(i), 2021, .2, .22, i%2) for i in range(120)]
    out = score(rows, draws=100)
    assert out['n'] == 120 and all(0 <= x['holm_p'] <= 1 for x in out['metrics'].values())
    with pytest.raises(ValueError): score(rows+[rows[0]], draws=100)

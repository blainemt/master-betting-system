import collections
import math
import pytest
import study


def row(i, day, home, away, hg, ag, season=2019):
    return dict(id=str(i), date=day, home=home, away=away, hg=hg, ag=ag, season=season)


def test_poisson_and_decay():
    assert study.prob(0) == 0
    assert study.prob(1) == pytest.approx(1 - 2 / math.e)
    a, b = study.means(collections.deque([0, 0, 0, 0, 4]))
    assert a == pytest.approx(.8)
    assert b > a


def test_same_date_isolation_and_current_outcome():
    prior = [row(i, f'2019-08-{i+1:02}', 'A', 'B', 1, 0) for i in range(5)]
    current = [row(6, '2019-08-07', 'A', 'C', 7, 0), row(7, '2019-08-07', 'A', 'D', 0, 1)]
    pred = study.predict(prior + current)
    assert pred[-1][2:4] == pred[-2][2:4]
    assert pred[-1][-1] == 0 and pred[-2][-1] == 1


def test_incomplete_season_rejected():
    with pytest.raises(ValueError, match='incomplete'):
        study.validate([row(1, '2019-08-01', 'A', 'B', 1, 0)])

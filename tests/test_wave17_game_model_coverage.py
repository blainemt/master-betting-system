"""Exact-strike frozen estimator routing without prices or retired artifacts."""
import pytest
from models.v2.games import runtime
import game_model
import top_lists


@pytest.mark.parametrize('market,side,line', [('ML','home',None),('SPREAD','away',14.5),('TOTAL','under',60.5)])
def test_top_lists_routes_existing_estimator(monkeypatch, market, side, line):
    monkeypatch.setattr(game_model, 'simulator', lambda: None)
    calls=[]
    def frozen(*args):
        calls.append(args)
        return dict(prob=.91,version='frozen-fixture')
    monkeypatch.setattr(runtime,'probability',frozen)
    row=dict(league='nfl',market=market,selection=side,line=line,ask=.88,mid=.02)
    assert top_lists.model_prob(row,'2026-10-29')['prob']==.91
    assert calls[0][3:]==(market,side,line)
    from engine import placeable
    assert len(placeable.select([dict(row,p_model=.91)])['rows']) == 1
    assert not placeable.select([dict(row,p_model=.91,ask=.70)])['rows']


@pytest.mark.parametrize('league', ['nba','nhl'])
def test_retirement_never_loads_frozen_artifact(monkeypatch, league):
    monkeypatch.setattr(runtime,'artifact',lambda *a: pytest.fail('retired artifact accessed'))
    assert runtime.probability(league,'2026-10-28',{},'ML','home',None) is None


def test_real_frozen_exact_side_and_strike():
    event=dict(home_abbr='HOU',away_abbr='TEN')
    def p(m,s,l):return runtime.probability('nfl','2026-10-29',event,m,s,l)['prob']
    assert p('ML','home',None)+p('ML','away',None)==pytest.approx(1)
    assert p('SPREAD','home',-3.5)+p('SPREAD','away',3.5)==pytest.approx(1)
    assert p('TOTAL','over',40.5)+p('TOTAL','under',40.5)==pytest.approx(1)
    assert p('TOTAL','over',30.5)>p('TOTAL','over',60.5)
    assert p('SPREAD','home',20.5)>p('SPREAD','home',-20.5)
    assert runtime.probability('nfl','2026-10-29',event,'TOTAL','over',40) is None
    assert runtime.snapshot('2026-10-29','HOU','TEN',False,'totals').features_asof.iloc[0]<'2026-10-29'

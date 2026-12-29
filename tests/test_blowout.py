import math
import sqlite3
from unittest.mock import patch

import pytest
from engine import blowout as b
import alt50


def test_normal_margin():
    assert b.probability(0,225) == pytest.approx(.2112995473)
    assert b.probability(-10) == pytest.approx(b.probability(10))
    assert b.probability(15) > b.probability(10) > b.probability(0)
    assert b.probability(None) is None
    assert b.probability(float('nan')) is None
    assert 0 <= b.probability(1000) <= 1
    assert b.probability(0,280) > b.probability(0,180)


def test_minutes_and_disabled_projection():
    assert not b.MINUTES_ADJUSTMENT_ENABLED
    assert b.adjusted_minutes(36, True, .5) == 33
    assert b.adjusted_minutes(20, False, .5) == 21.5
    assert b.adjusted_minutes(20, None, .5) == 20
    assert b.adjusted_minutes(20, True, None) == 20
    assert b.adjusted_minutes(48, False, 1) == 48
    assert b.adjust_projection(24,36,True,.5) == 24
    assert b.adjust_projection(24,36,True,.5,enabled=True) == 22
    assert b.adjust_projection(24,0,True,.5,enabled=True) == 24


def test_cache_pregame_cutoff_and_home_convention():
    c=sqlite3.connect(':memory:')
    c.execute('CREATE TABLE line_snapshot(league,event_id,market,selection,line,fetched_at,source)')
    for mk,side,line,at,source in [('SPREAD','away',11,'2026-10-21T18:00:00Z','ESPN odds'),('TOTAL','over',230,'2026-10-21T18:00:00Z','ESPN odds'),('SPREAD','home',-25,'2026-10-21T19:00:00Z','Kalshi'),('SPREAD','home',-1,'2026-10-22T00:01:00Z','ESPN odds')]:
        c.execute('INSERT INTO line_snapshot VALUES(?,?,?,?,?,?,?)',('nba','1',mk,side,line,at,source))
    row=dict(league='nba',event_id='1',start_utc='2026-10-22T00:00:00Z',shown_at='2026-10-21T20:00:00Z')
    r=b.cached(row,c)
    assert r['blowout_spread']==-11 and r['blowout_total']==230
    assert r['blowout_high'] and r['blowout_source']=='ESPN odds'
    assert b.cached(dict(row,shown_at='2026-10-21T17:00:00Z'),c)['blowout_prob'] is None
    assert b.cached(dict(row,league='nhl'),c)['blowout_prob'] is None
    c.close()


def test_portfolio_independent_of_minutes_flag():
    for spread in (-10,10,15):
        r=dict(league='nba',**b.risk('nba',spread))
        assert not b.eligible(r)
        with pytest.raises(ValueError,match='blowout'):
            alt50.parlay([dict(r,hit_prob=.9,yes_ask=80)])
    assert b.eligible(dict(league='nba',**b.risk('nba',2)))
    assert b.eligible(dict(league='nhl',**b.risk('nhl',12)))
    assert 'unknown' in b.label(dict(league='nba',**b.risk('nba')))
    assert not b.eligible(dict(league='nba',blowout_prob=.4,blowout_high=False))


def test_generic_parlay_cannot_select_high_risk():
    import picks
    row=dict(league='nba',**b.risk('nba',12))
    with patch.object(picks,'rank_legs',return_value=[]) as ranked:
        picks.build_parlays([row],sizes=[])
        ranked.assert_called_once_with([], 'balanced')


def test_app_selection_rejects_high_risk():
    import app_picks
    row=dict(league='nba',event_id='g',p=.9,**b.risk('nba',12))
    assert app_picks.select_legs([row],1,False) == []


def test_projection_flows_through_distribution_and_calibration():
    # Adjust exposure before rebuilding the count distribution; availability
    # remains the final multiplier rather than being reduced a second time.
    from scipy.stats import poisson
    from engine import tail_runtime
    original=poisson.sf(19,24)
    adjusted=poisson.sf(19,b.adjust_projection(24,36,True,.5,enabled=True))
    assert adjusted < original
    with patch.object(tail_runtime,'calibrate_over',side_effect=lambda lg,mk,p,pm:(p,'test')), patch.object(tail_runtime,'play_prob',return_value=(.8,'test')):
        result=tail_runtime.adjust('nba','PROP:player_points','over',adjusted)
    assert result['prob'] == pytest.approx(.8*adjusted)


def test_alt50_page_disables_high_risk(tmp_path):
    import app
    import daily_top50
    import ui_top50
    r=dict(rank=1,league='nba',who='Player',strike='2+ Rebounds',game='Away @ Home',start_pt='5 PM PT',hit_prob=.9,yes_ask=80,implied=.8,gap=.1,flags=[],kalshi_ticker='T',**b.risk('nba',12))
    snap=dict(rows=[r],params={},created_at='2026-10-21T19:00:00Z')
    with patch.object(app,'DB',str(tmp_path/'app.db')):
        app.init()
        with patch.object(daily_top50,'snapshots',return_value=[snap]):
            html=ui_top50.alt50_view(app,{'date':['2026-10-21']})
    assert 'Blowout risk' in html and 'P(15+) · High' in html
    assert '<input disabled' in html

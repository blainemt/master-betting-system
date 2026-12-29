from datetime import datetime, timezone
from unittest.mock import patch
import pytest
from engine import projection_guard as g
from models import registry
import top_lists

ROW = dict(league='nba', player='Test Player', market='PROP:player_points', selection='under', line=1., event_id='g1', home_abbr='BOS', away_abbr='NYK', start_utc='2026-11-01T00:00:00+00:00')
META = dict(league='nba', date='2026-10-31', generated='2026-10-31T00:00:00+00:00', model_version='test', players={'test player':dict(display='Test Player', athlete_id='12345', team='BOS', event_id='g1', markets={'player_points':dict(pmf=[.2,.3,.5],mean=1.3,family='test')})})

def test_effective_date_and_kill_switch(monkeypatch):
    monkeypatch.delenv('PROJECTION_PROVENANCE_GUARD', raising=False)
    assert not g.enabled('2026-10-30')
    assert g.enabled('2026-10-31')
    monkeypatch.setenv('PROJECTION_PROVENANCE_GUARD','0')
    assert not g.enabled('2026-10-31')

@pytest.mark.parametrize('hours,valid', [(0,True),(24,True),(24.001,False),(-.001,False)])
def test_age_boundary(hours,valid):
    from datetime import timedelta
    at=datetime(2026,10,31,tzinfo=timezone.utc)+timedelta(hours=hours)
    assert (g.reason(META,META['players']['test player'],ROW,'2026-10-31',at.isoformat()) is None)==valid

def test_team_event_and_missing_timestamp():
    pl=META['players']['test player']
    for changed in [dict(pl,team='LAL'),dict(pl,event_id='g2'),dict(pl,event_id=None)]:
        assert g.reason(META,changed,ROW,'2026-10-31',META['generated'])
    assert g.reason(dict(META,generated='2026-10-31'),pl,ROW,'2026-10-31',META['generated'])

def test_guard_abstains_retains_incumbent_and_logs(caplog):
    with patch('models.v2.runtime._load',return_value=META):
        result=top_lists.model_prob(dict(ROW,home_abbr='LAL'),'2026-10-31',META['generated'])
    assert result['prob'] is None
    assert result['model_incumbent']==.2
    assert 'abstain' in caplog.text

def test_prior_date_cannot_substitute_different_game():
    with patch('models.v2.runtime._load',side_effect=lambda lg,day: META if day=='2026-10-30' else None):
        result=top_lists.model_prob(dict(ROW,event_id='different'),'2026-10-31',META['generated'])
    assert result['prob'] is None

def test_integer_under_excludes_push_half_lines_unchanged(monkeypatch):
    monkeypatch.delenv('INTEGER_UNDER_FIX',raising=False)
    with patch('models.v2.runtime._load',side_effect=lambda lg,day: dict(META,date=day)):
        fn=registry.make_model_fn('nba')
        assert fn(ROW,ROW['market'],'under',1.,ROW['player'])==.2
        assert fn(ROW,ROW['market'],'over',1.,ROW['player'])==.5
        assert fn(ROW,ROW['market'],'under',1.5,ROW['player'])==.5
        old=dict(ROW,start_utc='2026-10-30T00:00:00+00:00')
        assert fn(old,ROW['market'],'under',1.,ROW['player'])==.5
        monkeypatch.setenv('INTEGER_UNDER_FIX','0')
        assert fn(ROW,ROW['market'],'under',1.,ROW['player'])==.5

def test_legacy_integer_left_limit():
    with patch('models.registry.v2.probabilities',return_value=None),patch('models.registry.prop_prob',return_value=.7) as call:
        assert registry.prop_side_prob(ROW,'player_points','under',1.,'Test')==pytest.approx(.3)
        assert call.call_args.args[2]<1.

def test_nhl_native_schedule_bridge(tmp_path,monkeypatch):
    import json
    p=tmp_path/'data/raw/nhl_v2/schedule';p.mkdir(parents=True)
    (p/'2026-10-31.json').write_text(json.dumps({'gameWeek':[{'games':[dict(id=123,homeTeam={'abbrev':'NJD'},awayTeam={'abbrev':'TBL'},startTimeUTC=ROW['start_utc'])]}]}))
    monkeypatch.setattr(g,'ROOT',tmp_path)
    row=dict(ROW,league='nhl',home_abbr='NJ',away_abbr='TB')
    assert g.event_matches(dict(event_id=123),row,'2026-10-31')
    assert not g.event_matches(dict(event_id=123),dict(row,away_abbr='NYR'),'2026-10-31')

def test_nfl_native_schedule_bridge(tmp_path,monkeypatch):
    p=tmp_path/'data/raw';p.mkdir(parents=True)
    (p/'nfl_games.csv').write_text('game_id,espn,home_team,away_team,gameday\n2026_08_CAR_GB,401873023,GB,CAR,2026-10-31\n')
    monkeypatch.setattr(g,'ROOT',tmp_path)
    row=dict(ROW,league='nfl',event_id='401873023',home_abbr='GB',away_abbr='CAR')
    assert g.event_matches(dict(event_id='2026_08_CAR_GB'),row,'2026-10-31')
    assert not g.event_matches(dict(event_id='2026_08_CAR_GB'),dict(row,event_id='other'),'2026-10-31')

def test_integer_empirical_quantiles_exclude_equality():
    data=dict(META,players={'test player':dict(META['players']['test player'],markets={'player_points':dict(quantiles=[0.,1.,1.,2.])})})
    with patch('models.v2.runtime._load',return_value=data):
        assert registry.prop_side_prob(ROW,'player_points','under',1.,'Test Player')==.3

def test_valid_projection_and_legacy_guard_disabled(monkeypatch):
    with patch('models.v2.runtime._load',return_value=META):
        value=top_lists.model_prob(ROW,'2026-10-31',META['generated'])
        assert value['prob']==.2
        assert value['model_incumbent']==.2
        monkeypatch.setenv('PROJECTION_PROVENANCE_GUARD','0')
        value=top_lists.model_prob(dict(ROW,event_id='wrong'),'2026-10-31','2026-11-03T00:00:00+00:00')
        assert value['prob']==.2

def test_missing_projection_has_no_model():
    with patch('models.v2.runtime._load',return_value=None):
        assert top_lists.model_prob(ROW,'2026-10-31',META['generated']) is None

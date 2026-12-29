"""Daily forecast rejection must never be treated as an absent forecast."""
from pathlib import Path
from types import SimpleNamespace

import pytest

import app_picks
import top_lists
from engine import projection_guard
from models import capture_alias, capture_probabilities, registry
from models.grade_evidence import ALIASES
from models.harness import norm_name
from models.v2 import runtime

DAY = '2026-12-02'
PREV = '2026-12-01'
PRED = Path(__file__).resolve().parents[1] / 'data/predictions'
pytestmark = pytest.mark.skipif(not all((PRED / f'nba_{d}.json').exists() for d in (DAY, PREV)), reason='daily NBA fixtures unavailable')


def row(name, market='player_points', line=.5):
    return dict(league='nba', player=name, market='PROP:'+market, selection='over', line=line)


def event_for(player):
    return dict(league='nba', event_id=str(player['event_id']), home_abbr=player['team'],
                away_abbr='TEST', start_utc='2026-12-02T22:00:00+00:00')


@pytest.fixture(autouse=True)
def guards(monkeypatch):
    monkeypatch.setattr(projection_guard, 'enabled', lambda *a, **k: False)


@pytest.mark.parametrize('name', ['Jordan Clarkson', 'Josh Hart', 'Yanic Konan Niederhauser'])
def test_out_stops_all_paths(name, monkeypatch):
    pl = runtime.players('nba', DAY)[norm_name(name)]
    r = row(name)
    event = event_for(pl)
    r['event_id'] = event['event_id']
    monkeypatch.setitem(ALIASES, ('nba', norm_name(name)), str(pl['athlete_id']))
    monkeypatch.setattr(registry, '_dates', lambda event: (None, DAY, PREV))
    monkeypatch.setattr('models.nba_event_forecasts.dates', lambda event: (DAY, PREV))
    adapter = SimpleNamespace(model_prob=lambda *a: None, _reg=None)
    masses = runtime.probabilities('nba', DAY, name, 'player_points', .5)
    assert masses['saturated'] and masses['over'] == 0
    for result in (top_lists.model_prob(r, DAY), capture_probabilities.local_model(adapter, event, r),
                   capture_alias.local_model(adapter, event, r)):
        assert result['prob'] is None
        assert 'player listed Out' in result['skip']
    pred = dict(player=name, market='player_points', prediction_date=DAY)
    assert app_picks.model_over(adapter, event, pred, .5) is None


def test_normal_and_missing_today_fallback(monkeypatch):
    today = runtime.players('nba', DAY)
    prior = runtime.players('nba', PREV)
    selected = None
    for key, pl in today.items():
        if not pl.get('display') or not pl.get('team') or not pl.get('event_id'): continue
        p = runtime.probabilities('nba', DAY, pl['display'], 'player_points', 15.5)
        if p and not p.get('saturated') and not p.get('rejected') and not runtime.forecast_skip(pl, pl['markets']['player_points'], p) and not pl.get('cold_start'):
            selected = pl; break
    assert selected
    r = row(selected['display'], line=15.5)
    expected = top_lists.model_prob(r, DAY)['prob']
    assert 0 < expected < 1
    event = event_for(selected)
    pred = dict(player=selected['display'], market='player_points', prediction_date=DAY)
    assert app_picks.model_over(SimpleNamespace(_reg=None), event, pred, 15.5) == pytest.approx(expected)
    original = runtime._load
    monkeypatch.setattr(runtime, '_load', lambda league, day: None if day == DAY else original(league, day))
    candidate = next((pl for pl in prior.values() if pl.get('display') and not pl.get('cold_start') and
                      (p := runtime.probabilities('nba', PREV, pl['display'], 'player_points', 15.5)) and
                      not p.get('saturated') and not p.get('rejected') and
                      not runtime.forecast_skip(pl, pl['markets']['player_points'], p)), None)
    assert candidate
    assert top_lists.model_prob(row(candidate['display'], line=15.5), DAY)['prob'] == pytest.approx(
        runtime.probabilities('nba', PREV, candidate['display'], 'player_points', 15.5)['over'])


def test_saturated_non_out_stops_and_app_matches():
    pl = runtime.players('nba', DAY)[norm_name('Taylor Hendricks')]
    r = row('Taylor Hendricks', 'player_points_rebounds_assists', 4.5)
    result = top_lists.model_prob(r, DAY)
    assert result['prob'] is None and result['skip'] == 'saturated model_p'
    pred = dict(player=pl['display'], market='player_points_rebounds_assists', prediction_date=DAY)
    assert app_picks.model_over(SimpleNamespace(_reg=None), event_for(pl), pred, 4.5) is None


def test_capture_fallback_only_when_first_day_absent(monkeypatch):
    player = dict(display='Fallback Player', athlete_id='12345', team='NY', event_id='game',
                  markets={'player_points': {'pmf': [.2, .3, .5]}})
    payload = dict(league='nba', date=PREV, players={'fallback player': player})
    monkeypatch.setattr(runtime, '_load', lambda league, day: payload if day == PREV else None)
    monkeypatch.setattr(runtime, 'participation_review', lambda *a, **kw: None)
    monkeypatch.setattr(registry, '_dates', lambda e: (None, DAY, PREV))
    monkeypatch.setattr('models.nba_event_forecasts.dates', lambda e: (DAY, PREV))
    monkeypatch.setitem(ALIASES, ('nba', 'fallback player'), '12345')
    event = dict(league='nba', event_id='game', home_abbr='NY', away_abbr='BOS',
                 start_utc='2026-12-02T22:00:00+00:00')
    r = row('Fallback Player'); r['event_id'] = 'game'
    for module in (capture_probabilities, capture_alias):
        result = module.local_model(SimpleNamespace(), event, r)
        assert result['prediction_date'] == PREV
        assert result['prob'] == pytest.approx(.8)


def test_app_list_agree_across_sample():
    player = runtime.players('nba', DAY)[norm_name('Jordan Clarkson')]
    event = event_for(player)
    for line in (.5, 1.5, 2.5, 4.5, 9.5):
        result = top_lists.model_prob(row('Jordan Clarkson', line=line), DAY)
        pred = dict(player='Jordan Clarkson', market='player_points', prediction_date=DAY)
        assert app_picks.model_over(SimpleNamespace(_reg=None), event, pred, line) == result['prob']

"""Offline fixtures only; injected transports never access a network."""
import copy
import json
from pathlib import Path
import pytest
from research.live_snipe import live_state as ls, freshness as fr
from research.live_snipe.select_combo import to_leg

NOW = 1800000000.

@pytest.fixture
def summary():
    return json.loads((Path(__file__).parent / 'fixtures/live_nba.json').read_text())

@pytest.fixture
def row():
    return dict(ticker='PROP-X', game='BOS@NYK', player='Test Player', stat='pts', strike=26,
                ask=.88, bid=.86, est=.99, starter=False)


def test_parse(summary):
    s = ls.parse_summary(summary, NOW)
    assert s['rem_game'] == 5 and s['elapsed'] == 43
    assert s['lead_home'] == 5 and s['scores']['NYK'] == 100
    assert s['players']['Test Player']['mins'] == 30.5
    assert s['players']['Test Player']['on_floor'] is None


def test_recompute_and_side(summary, row):
    s = ls.parse_summary(summary, NOW)
    yes, flags = ls.estimate_live_prop(row, s)
    no, _ = ls.estimate_live_prop(dict(row, side='no', ask=.14, bid=.12), s)
    assert 0 < yes < 1 and flags == []
    assert no == pytest.approx(1 - yes)
    s['players']['Test Player']['pts'] = 26
    assert ls.estimate_live_prop(row, s)[0] > yes


def test_missing_inputs(summary, row):
    s = ls.parse_summary(summary, NOW)
    del s['players']['Test Player']['pts']
    assert ls.estimate_live_prop(row, s)[0] is None


def test_cache_preserves_timestamp(summary):
    calls = []
    def get(url):
        calls.append(url)
        return summary
    assert ls.fetch_live_state('123', get, lambda: NOW)['fetched_at'] == NOW
    assert ls.fetch_live_state('123', get, lambda: NOW + 10)['fetched_at'] == NOW
    assert len(calls) == 1
    ls.fetch_live_state('123', get, lambda: NOW + 16)
    assert len(calls) == 2


def test_rescan_recomputes_and_does_not_double_blend(summary, row):
    def get(url):
        return summary if 'espn.com' in url else {'market': {'yes_ask_dollars': '.88', 'yes_bid_dollars': '.86', 'status': 'active'}}
    r = fr.rescan_public([row], {'BOS@NYK': '123'}, get=get, clock=lambda: NOW)[0]
    assert r['est_stale'] is False and r['est'] != row['est']
    assert r['starter'] is True and r['scan_ts'] == NOW
    assert to_leg(r)['p'] == r['p_model']
    r['quote_ts'] = NOW - 61
    v = fr.check({'legs': [row]}, [r], None, None, now=NOW)
    assert any('quote stale' in reason for reason in v['reasons'])


def test_blowout_pbp_and_rules(summary, row):
    summary['header']['competitions'][0]['competitors'][0]['score'] = '120'
    summary['plays'] = [{'period': {'number': 4}, 'homeScore': 120, 'awayScore': 95}] * 5
    s = ls.parse_summary(summary, NOW)
    assert s['blowout_high'] and s['garbage_time']
    _, flags = ls.estimate_live_prop(row, s)
    assert 'garbage_time' in flags


def test_overtime(summary):
    summary['header']['competitions'][0]['status'].update(period=5, displayClock='2:00')
    s = ls.parse_summary(summary, NOW)
    assert s['rem_game'] == 2 and s['elapsed'] == 51


def test_possession_pace(summary):
    summary['boxscore']['teams'] = [{'statistics': [
        {'name': 'fieldGoalsMade-fieldGoalsAttempted', 'displayValue': '40-80'},
        {'name': 'freeThrowsMade-freeThrowsAttempted', 'displayValue': '10-20'},
        {'name': 'offensiveRebounds', 'displayValue': '8'},
        {'name': 'turnovers', 'displayValue': '10'}]}] * 2
    s = ls.parse_summary(summary, NOW, season_pace=99)
    assert s['pace_ratio'] == pytest.approx((80 + .44 * 20 - 8 + 10) * 48 / 43 / 99)


def test_fresh_recomputed_prop_can_pass_and_risk_aborts(summary, row):
    from engine.parlay_rules import admit
    row.update(strike=25)
    def get(url):
        return summary if 'espn.com' in url else {'market': {'yes_ask_dollars': '.88', 'yes_bid_dollars': '.86', 'status': 'active'}}
    r = fr.rescan_public([row], {'BOS@NYK': '124'}, get=get, clock=lambda: NOW)[0]
    plan = dict(legs=[row], yes_price=.88)
    quote = dict(status='open', yes_price=.88)
    assert fr.check(plan, [r], quote, NOW, now=NOW)['ok']
    r['blowout_high'] = True
    assert not admit(to_leg(r))[0]
    r['blowout_high'] = False
    r['fouls'] = 4
    assert not admit(to_leg(r))[0]
    r['scan_ts'] = NOW - 61
    assert not fr.check(plan, [r], quote, NOW, now=NOW)['ok']


def test_recent_events_and_optional_team_evidence(summary):
    summary['boxscore']['players'][0]['team'] = {'abbreviation': 'NY'}
    athlete = summary['boxscore']['players'][0]['statistics'][0]['athletes'][0]
    athlete['active'] = True
    summary['boxscore']['teams'] = [{'team': {'abbreviation': 'NY'}, 'statistics': [
        {'name': 'fouls', 'displayValue': '17'}]}]
    summary['plays'] = [
        {'text': 'Player makes shot', 'scoringPlay': True, 'period': {'number': 4},
         'clock': {'displayValue': '5:05'}, 'homeScore': 100, 'awayScore': 95},
        {'text': 'Player defensive foul', 'type': {'text': 'Personal Foul'}},
        {'text': 'Reserve enters the game', 'type': {'text': 'Substitution'}},
        {'text': 'Player defensive rebound'},
        {'text': '', 'scoringPlay': True}]
    state = ls.parse_summary(summary, NOW)
    assert state['team_fouls'] == {'NYK': 17}
    assert state['players']['Test Player']['team'] == 'NYK'
    assert state['players']['Test Player']['on_floor'] is True
    assert [e['category'] for e in state['recent_events']] == ['substitution', 'foul', 'scoring']
    assert state['recent_events'][-1]['clock'] == '5:05'
    assert state['pbp_available'] is True


def test_recent_events_bounded_and_no_invention(summary):
    assert ls.parse_summary(summary, NOW)['recent_events'] == []
    plays = [{'text': f'Foul {i}', 'type': {'text': 'Foul'}} for i in range(20)]
    assert [p['text'] for p in ls.recent_events(plays)] == [f'Foul {i}' for i in range(19, 7, -1)]
    assert ls.recent_events([{'text': 'missed shot'}, {'scoringPlay': True}]) == []

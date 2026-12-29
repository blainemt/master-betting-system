"""SAC@LAC regression: ESPN calls the home team "LA Clippers" while Kalshi titles it "Los Angeles C",
so name matching alone dropped every Kalshi quote for that game. Ticker team codes now map first."""
import app

EV = dict(event_id='401909842', league='nba', start_utc='2026-10-22T02:30:00+00:00',
          home='LA Clippers', away='Sacramento Kings', home_abbr='LAC', away_abbr='SAC')
LAL = dict(event_id='401909092', league='nba', start_utc='2026-10-22T02:00:00+00:00',
           home='Los Angeles Lakers', away='Golden State Warriors', home_abbr='LAL', away_abbr='GS')


def test_team_match_la_short_name():
    assert app.team_match('Los Angeles C', 'LA Clippers')
    assert not app.team_match('Los Angeles L', 'LA Clippers')
    assert app.team_match('Los Angeles L', 'Los Angeles Lakers')
    assert app.team_match('Sacramento', 'Sacramento Kings')


def test_sac_lac_event_maps_by_ticker_and_by_name():
    ke = dict(event_ticker='KXNBAGAME-26OCT21SACLAC', title='Sacramento at Los Angeles C')
    assert app.match_kalshi_event('nba', ke, [LAL, EV])['event_id'] == '401909842'
    # Name-only fallback (unrecognised ticker codes) must also find it now.
    ke2 = dict(event_ticker='KXNBAGAME-26OCT21XXXYYY', title='Sacramento vs Los Angeles C')
    assert app.match_kalshi_event('nba', ke2, [LAL, EV])['event_id'] == '401909842'


def test_espn_kalshi_code_aliases():
    ke = dict(event_ticker='KXNBASPREAD-26OCT21GSWLAL', title='Golden State at Los Angeles L')
    assert app.match_kalshi_event('nba', ke, [EV, LAL])['event_id'] == '401909092'
    assert app.kalshi_side('nba', 'Golden State', LAL, 'KXNBAGAME-26OCT21GSWLAL-GSW') == 'away'


def test_sides_for_clippers_markets():
    assert app.kalshi_side('nba', 'Los Angeles C', EV, 'KXNBAGAME-26OCT21SACLAC-LAC') == 'home'
    assert app.kalshi_side('nba', 'Sacramento', EV, 'KXNBAGAME-26OCT21SACLAC-SAC') == 'away'
    # Spread tickers carry the strike after the code (LAC3); name path still resolves.
    assert app.kalshi_side('nba', 'Los Angeles C', EV, 'KXNBASPREAD-26OCT21SACLAC-LAC3') == 'home'
    assert app.kalshi_side('nba', 'Los Angeles C', EV) == 'home'


def test_wrong_day_does_not_map():
    ke = dict(event_ticker='KXNBAGAME-26OCT23SACLAC', title='Sacramento at Los Angeles C')
    assert app.match_kalshi_event('nba', ke, [EV]) is None

"""BUG-038: scripts/nfl_pool team-code join dropped Jaguars (JAX vs Kalshi JAC) and Rams (nflverse LA vs Kalshi LAR) legs."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from scripts import nfl_pool


def _mkt(ev, ticker, name, strike=40.5):
    return dict(status='active', event_ticker=ev, ticker=ticker, yes_sub_title=name + ': 41+',
                floor_strike=strike, yes_ask_dollars='0.55', no_ask_dollars='0.47',
                yes_bid_dollars='0.53', no_bid_dollars='0.45')


def _pred(display, team, event_id):
    pmf = [0.0] * 100; pmf[50] = 1.0
    return {'players': {display: {'display': display, 'team': team, 'event_id': event_id,
                                  'markets': {'player_reception_yds': {'pmf': pmf}}}}}


def test_canon_maps_kalshi_codes():
    assert nfl_pool.canon('JAX') == 'JAC'
    assert nfl_pool.canon('LA') == 'LAR'
    assert nfl_pool.canon('WSH') == 'WAS'
    assert nfl_pool.canon('LAR') == 'LAR' and nfl_pool.canon('SF') == 'SF'
    assert nfl_pool.event_code('2026_15_PIT_JAX') == 'PITJAC'
    assert nfl_pool.event_code('2026_15_LA_SF') == 'LARSF'


def test_jaguars_prop_leg_is_priced():
    m = _mkt('KXNFLRECYDS-26DEC14PITJAC', 'KXNFLRECYDS-26DEC14PITJAC-JAXBTHOMAS11-41', 'Brian Thomas Jr.')
    rows = nfl_pool.build_pool([m], _pred('Brian Thomas', 'JAX', '2026_15_PIT_JAX'))
    assert len(rows) == 1 and rows[0]['game'] == 'PITJAC'


def test_rams_prop_leg_is_priced():
    m = _mkt('KXNFLRECYDS-26DEC13LARSF', 'KXNFLRECYDS-26DEC13LARSF-LARPNACUA17-41', 'Puka Nacua')
    rows = nfl_pool.build_pool([m], _pred('Puka Nacua', 'LA', '2026_15_LA_SF'))
    assert len(rows) == 1


def test_jaguars_moneyline_from_espn_games_file():
    m = dict(status='active', event_ticker='KXNFLGAME-26DEC14PITJAC', ticker='KXNFLGAME-26DEC14PITJAC-JAC',
             yes_ask_dollars='0.60', no_ask_dollars='0.42', yes_bid_dollars='0.58', no_bid_dollars='0.40')
    games = [dict(league='NFL', away_abbr='PIT', home_abbr='JAX', p_home_win=0.62)]
    rows = nfl_pool.build_pool([m], {'players': {}}, games)
    assert len(rows) == 1 and rows[0]['model_pre_nfl_haircut'] > 0.5  # JAC ticker = home side

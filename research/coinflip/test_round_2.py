"""Regression checks for prices, complemented probabilities and prospective grading."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import epoch, load
from detect import contract, quote_for_side, scan, score_pregame, validate
from grade import group_summary, outcome_record
from test_coinflip import leg, policy
from two_sided import exact_forecast, representatives, side_probability, side_quote


def native():
    return dict(yes_ask=.6,yes_bid=.4,no_ask=.6,yes_ask_size=12,yes_bid_size=7)


def test_no_ask_uses_yes_bid_and_its_depth():
    quote=native()
    assert side_quote(quote,'yes')==(.6,12.,None)
    assert side_quote(quote,'no')==(.6,7.,None)
    assert side_quote(dict(quote,no_ask=.4),'no')[2]=='nonreciprocal_no_ask'
    assert side_quote(dict(quote,yes_bid=.7),'yes')[2]=='crossed_quote'
    assert side_quote(dict(quote,yes_bid_size=None),'no')==(.6,None,None)


def test_api_dollars_and_legacy_cent_units():
    market=dict(yes_bid_dollars='.4',yes_ask_dollars='.6',no_ask_dollars='.6',yes_bid_size_fp='7')
    assert quote_for_side(market,'no')==(.6,7.)
    assert quote_for_side(dict(yes_bid=40,yes_ask=60,no_ask=60,yes_bid_size=7),'no')==(.6,7.)
    with pytest.raises(ValueError):quote_for_side(dict(market,no_ask_dollars='.4'),'no')


def test_no_probability_is_complement_of_native_yes_only():
    assert side_probability(.12,'no')==pytest.approx(.88)
    assert side_probability(.12,'yes')==pytest.approx(.12)
    assert side_probability(float('nan'),'no') is None
    assert side_probability(1.2,'yes') is None


def test_legacy_yes_certification_cannot_admit_no():
    no=dict(leg(),side='no')
    assert not validate(no,policy(),1800000000.)['qualified']
    explicit=policy();explicit['tests'][0]['side']='no'
    assert validate(dict(leg(),side='no'),explicit,1800000000.)['qualified']


def test_degenerate_pregame_prop_is_rejected():
    row=dict(leg(),side='no',market='PROP:player_rebounds',model_yes_p=0.,model_mean=0.)
    out=validate(row,policy(),1800000000.)
    assert 'degenerate_pregame_prop_distribution' in out['rejections']
    assert not out['qualified']


def test_no_binary_and_scalar_settlements():
    yes=dict(flag_id='y',ticker='T',side='yes')
    no=dict(flag_id='n',ticker='T',side='no')
    market=dict(status='finalized',result='yes',settlement_value_dollars='1')
    assert outcome_record(yes,market)['y']==1
    assert outcome_record(no,market)['y']==0
    scalar=outcome_record(no,dict(market,settlement_value_dollars='.43'))
    assert scalar['y'] is None and scalar['native_yes_y'] is None
    assert scalar['side_payout']==pytest.approx(.57)


def test_forward_grader_keeps_both_sides_and_first_observation():
    late=dict(flag_id='late',ticker='T',side='yes',qualified=False,observed_at='2026-11-05T02:00Z',game_key='nba:1')
    early=dict(late,flag_id='early',observed_at='2026-11-05T01:00Z')
    no=dict(early,flag_id='no',side='no')
    flags={r['flag_id']:r for r in (late,early,no)}
    graded={'early':{'y':0},'late':{'y':1},'no':{'y':1}}
    group=group_summary(flags,graded,False)
    assert group['unique_contract_sides']==2 and group['distinct_native_contracts']==1
    assert group['wins']==1
    assert group['by_side']['yes']['wins']==0
    assert group['by_side']['no']['wins']==1
    assert group['independent_games_n']==1


def test_independent_game_selection_does_not_replace_missing_settlement():
    rows=[dict(ticker='A',side='yes',game='nba:1',fetched_at='2026-11-05T01:00Z',y=None),
          dict(ticker='B',side='yes',game='nba:1',fetched_at='2026-11-05T01:00Z',y=1)]
    assert representatives(rows)==[rows[0]]


def fixture_state(now=1800000000.):
    at=datetime.fromtimestamp(now,timezone.utc).isoformat()
    return dict(key='27JAN15AWYHOM',event_id='1',league='nba',state='pre',
        start_utc=datetime.fromtimestamp(now+3600,timezone.utc).isoformat(),state_at=at,
        teams={'home':dict(abbr='HOM',name='Home'), 'away':dict(abbr='AWY',name='Away')})


def fixture_market():
    return dict(ticker='KXNBAPTS-27JAN15AWYHOM-HOMPLAYER0-20',series='KXNBAPTS',league='nba',
        event_ticker='KXNBAPTS-27JAN15AWYHOM',yes_sub_title='Player: 20+',
        strike_type='greater',floor_strike=19.5,yes_ask_dollars='.72',yes_bid_dollars='.65',
        no_ask_dollars='.35',yes_bid_size_fp='7',yes_ask_size_fp='9')


def test_scanner_finds_no_only_band_and_retains_yes_probability():
    state,market=fixture_state(),fixture_market()
    forecast=dict(id=1,event_id='1',player='Player',market='player_points',line=19.5,
        league='nba',model='pure_v2',locked_at='2027-01-15T06:00Z',start_utc=state['start_utc'],prob=.1,mean=10.)
    rows,_=scan([market],[state],dict(forecasts=[forecast],news=[],events=[]),policy(),1800000000.,live_model=False)
    assert len(rows)==1 and rows[0]['side']=='no'
    assert rows[0]['p']==pytest.approx(.9) and rows[0]['model_yes_p']==.1
    assert rows[0]['price']==.35 and rows[0]['depth']==7
    assert 'model_ge85' in rows[0]['triggers']
    assert not rows[0]['qualified'] and not rows[0]['order_ready']


def test_historical_model_matching_rejects_live_pregame_projection():
    row=dict(league='nba',event_id='1',player='Player',market='PROP:player_points',line=19.5,
        floor_strike=19.5,threshold=20,fetched_at='2026-11-05T02:00Z',start_utc='2026-11-05T01:00Z')
    assert exact_forecast(row,{}) is None


def test_team_total_requires_exact_team_and_rung():
    market=fixture_market();market.update(series='KXNBATEAMTOTAL',
        ticker='KXNBATEAMTOTAL-27JAN15AWYHOM-HOM110',floor_strike=109.5)
    row=contract(market,fixture_state())
    assert row['market']=='TEAM_TOTAL' and row['family']=='team_total'
    assert row['team']=='HOM' and row['threshold']==110 and row['line']==109.5
    with pytest.raises(ValueError,match='team-total'):
        contract(dict(market,floor_strike=110),fixture_state())
    with pytest.raises(ValueError,match='team-total'):
        contract(dict(market,ticker='KXNBATEAMTOTAL-27JAN15AWYHOM-BAD110'),fixture_state())


def test_team_total_cannot_borrow_other_team_or_game_forecast():
    market=fixture_market();market.update(series='KXNBATEAMTOTAL',
        ticker='KXNBATEAMTOTAL-27JAN15AWYHOM-HOM110',floor_strike=109.5)
    row=contract(market,fixture_state())
    forecast=dict(ticker=row['ticker'],event_id='1',market='TOTAL',selection='over',line=109.5,
        source='our_model',model_at='2027-01-15T06:00Z',features_asof='2027-01-15T06:00Z',
        model_version='pure',prob=.9)
    ctx=dict(forecasts=[],game_forecasts=[forecast])
    assert score_pregame(dict(row),ctx,1800000000.)['p'] is None
    forecast.update(market='TEAM_TOTAL',team='AWY')
    assert score_pregame(dict(row),ctx,1800000000.)['p'] is None
    forecast['team']='HOM'
    assert score_pregame(dict(row),ctx,1800000000.)['p']==.9


def test_empty_policy_still_cannot_promote_research():
    assert load(Path(__file__).parent/'policy.json')['certified_triggers']==[]

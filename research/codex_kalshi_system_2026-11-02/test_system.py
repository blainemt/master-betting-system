"""Risk and time-boundary tests for the read-only planner and replay selector."""
import copy
from datetime import timedelta
import json
from pathlib import Path
import sys
import pytest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from common import cost, fee, kelly, select, stamp
from daily_plan import allocate, plan, validate

ASOF=stamp('2026-11-02T22:30:00+00:00')
DAY='2026-11-02'


@pytest.fixture
def policy():
    return json.loads((HERE/'policy.json').read_text())


@pytest.fixture
def candidate(policy):
    # Synthetic contract identity; no real quote or false verification receipt.
    return dict(ticker='KXTEST-26NOV02-PLAYER-10',selection='over',ask=.50,bid=.48,ask_size=100,
        model_p=.70,player='Test Player',player_key='test player',event_id='test_game',sport='nba',
        market='player_points',line=9.5,captured_at=ASOF.isoformat(),start_utc='2026-11-02T23:00:00+00:00',
        model_policy=policy['model_policy'],probability_asof='2026-11-02T00:00:00+00:00',
        projection_generated_at=ASOF.isoformat(),state='pre',availability_confirmed=True,rules_verified=True,
        role_status='stable',injury_status='clear',fee_schedule_verified=True,calibration_status='research_only')


def test_fee_rounding_and_kelly():
    assert fee(.5)==pytest.approx(.02)
    assert fee(.5,quantum='.0001')==pytest.approx(.0175)
    assert fee(.5,100)==pytest.approx(1.75)
    assert fee(.5,rate=0)==0
    assert cost(.5)==pytest.approx(.52)
    assert kelly(.60,.52)==pytest.approx(.25*.08/.48)
    assert kelly(.50,.52)==0


@pytest.mark.parametrize('price',[0,1,float('nan'),float('inf'),True])
def test_invalid_fee_inputs(price):
    with pytest.raises(ValueError):fee(price)


def test_complete_candidate(candidate,policy):
    assert validate(candidate,ASOF,DAY,policy) is None


@pytest.mark.parametrize('field,value,reason',[
    ('captured_at','2026-11-02T22:24:59+00:00','stale_quote'),
    ('captured_at','2026-11-02T22:30:01+00:00','future_quote_or_started_event'),
    ('start_utc','2026-11-02T22:30:00+00:00','future_quote_or_started_event'),
    ('projection_generated_at','2026-11-02T22:30:01+00:00','stale_or_future_projection'),
    ('probability_asof','2026-11-02T23:30:00+00:00','stale_or_future_projection'),
    ('captured_at','2026-11-02T22:30:00','invalid_or_naive_timestamp'),
    ('model_p',float('nan'),'invalid_probability_price_or_side'),
    ('bid',.51,'missing_or_crossed_book'),
    ('availability_confirmed',False,'availability_not_confirmed'),
    ('rules_verified',False,'settlement_rules_not_verified'),
    ('role_status','unknown','role_not_verified'),
    ('injury_status','questionable','injury_not_cleared'),
    ('fee_schedule_verified',False,'fee_schedule_not_verified'),
    ('taker_fee_rate',-.01,'invalid_fee_rate'),
    ('sport','nfl','unreviewed_model_version'),
])
def test_rejections(candidate,policy,field,value,reason):
    candidate[field]=value
    assert validate(candidate,ASOF,DAY,policy)==reason


def test_no_round_up_to_minimum_at_ten_dollars(candidate,policy):
    assert allocate([candidate],10,policy)==[]


def test_integer_sizing_covers_fees_depth_and_risk(candidate,policy):
    out=allocate([candidate],100,policy)
    assert len(out)==1
    assert out[0]['contracts']==3
    assert out[0]['stake']==pytest.approx(1.56)  # aggregate fee 6c
    assert out[0]['stake']<=2
    candidate['ask_size']=1
    assert allocate([candidate],100,policy)[0]['contracts']==1
    candidate['ask_size']=None
    assert allocate([candidate],100,policy)==[]


def test_duplicate_player_and_game_caps(candidate,policy):
    same_player=dict(candidate,ticker='KXTEST-OTHER')
    different_player=dict(candidate,ticker='KXTEST-THIRD',player_key='second')
    out=allocate([candidate,same_player,different_player],100,policy)
    assert len(out)==2
    assert sum(r['stake'] for r in out)<=3+1e-8


def test_existing_exposure_and_cash(candidate,policy):
    assert allocate([candidate],100,policy,exposure={'available_cash':.1})==[]
    assert allocate([candidate],100,policy,exposure={'total_at_risk':10})==[]
    assert allocate([candidate],100,policy,exposure={'event_at_risk':{'test_game':3}})==[]
    assert allocate([candidate],100,policy,exposure={'players':[['nba','test player']]})==[]


def test_no_promotion_bypass(candidate,policy):
    candidate.update(calibration_status='validated',segment='nba_main')
    policy['validated_segments']=['nba_main']
    account=dict(verified=True,captured_at=ASOF.isoformat(),available_cash=100,total_at_risk=0,high_water_bankroll=100)
    result=plan([candidate],ASOF,DAY,100,policy,True,account)
    assert result['recommended_bets']==[]
    assert result['research_paper_bets']
    assert result['research_paper_bets'][0]['status']=='paper_only'
    policy['status']='validated'
    assert plan([candidate],ASOF,DAY,100,policy,False,account)['recommended_bets']
    assert plan([candidate],ASOF,DAY,100,policy)['recommended_bets']==[]


def test_maker_price_below_ask_and_expiry(candidate,policy):
    out=allocate([candidate],100,policy,'maker')
    assert out[0]['price_limit']==.48
    assert stamp(out[0]['expire_at'])==ASOF+timedelta(minutes=5)
    assert out[0]['fill_assumption']=='not guaranteed'


def test_selector_never_reads_outcomes(candidate):
    rows=[dict(candidate,ticker='KXTEST-A',y=1),dict(candidate,ticker='KXTEST-B',player_key='b',event_id='b',model_p=.8,y=0)]
    a=select(rows)
    for r in rows:r['y']=1-r['y']
    b=select(rows)
    assert [r['ticker'] for r in a]==[r['ticker'] for r in b]


def test_daily_cap(candidate,policy):
    rows=[dict(candidate,ticker=f'KXTEST-{i}',event_id=f'game{i}',player_key=f'player{i}') for i in range(20)]
    out=allocate(rows,100,policy)
    assert len(out)<=6
    assert sum(r['stake'] for r in out)<=10


def test_wrong_date_never_appears_on_watchlist(candidate,policy):
    candidate['start_utc']='2026-11-04T01:00:00+00:00'
    candidate.update(ask=.1,bid=.08)
    p=plan([candidate],ASOF,DAY,100,policy,True)
    assert p['zero_stake_watchlist']==[]
    assert p['rejection_counts']=={'outside_requested_PT_date':1}


def test_malformed_candidate_is_rejected(policy):
    assert plan([None,{}],ASOF,DAY,100,policy)['recommended_bets']==[]


def test_small_winning_sample_cannot_pass_evidence_gate(policy):
    from assess_edge import assess
    rows=[]
    for i in range(3):
        t=ASOF+timedelta(days=i)
        rows.append(dict(ticker=f'KXTEST-{i}',side='yes',event_id=f'event{i}',segment='nba_main',
            entered_at=t.isoformat(),start_utc=(t+timedelta(hours=1)).isoformat(),
            quote_at=t.isoformat(),forecast_at=t.isoformat(),settled_at=(t+timedelta(hours=4)).isoformat(),
            contracts=1,outlay=.5,payout=1,model_p=.99,result='win',decision_locked=True,policy_hash='unchanged',
            order_type='taker',fill_evidence='taker_paper_observed_depth'))
    r=assess(rows,policy)
    assert r['roi']==1
    assert r['promotion_evidence_passed'] is False
    assert 'fewer_than_60_dates' in r['failed_gates']


def test_maker_touches_cannot_pass_fill_gate(policy):
    from assess_edge import assess
    r=dict(ticker='KXTEST',side='yes',event_id='e',segment='nba_main',entered_at=ASOF.isoformat(),
        start_utc=(ASOF+timedelta(hours=1)).isoformat(),quote_at=ASOF.isoformat(),forecast_at=ASOF.isoformat(),
        settled_at=(ASOF+timedelta(hours=4)).isoformat(),contracts=1,outlay=.5,payout=1,model_p=.99,
        result='win',decision_locked=True,policy_hash='x',order_type='maker',fill_evidence='ask_touched_limit')
    result=assess([r],policy)
    assert 'maker_fill_evidence_missing' in result['failed_gates']
    assert 'unproven_execution_evidence' in result['failed_gates']


def test_drawdown_scales_down_and_stops(candidate,policy):
    account=dict(verified=True,captured_at=ASOF.isoformat(),available_cash=90,total_at_risk=0,high_water_bankroll=100)
    p=plan([candidate],ASOF,DAY,90,policy,True,account)
    assert p['risk_multiplier']==.5
    assert p['research_paper_bets'][0]['stake']<=.9
    p=plan([candidate],ASOF,DAY,80,policy,True,account)
    assert p['risk_multiplier']==0
    assert p['research_paper_bets']==[]
    assert p['stop_reason']=='20pct_bankroll_drawdown'

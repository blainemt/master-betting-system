from datetime import datetime, timezone, timedelta
import pytest
from engine.conservative_review import probability, eligible, validate_slip

NOW=datetime(2026,11,2,22,tzinfo=timezone.utc)
def candidate(**kw):
    row=dict(raw=.98,league='nba',market='player_rebounds',ask=.9,
             start_utc=(NOW+timedelta(hours=3)).isoformat(),state='pre',
             captured_at=NOW.isoformat(),injuries_at=NOW.isoformat(),generated=NOW.isoformat(),
             injury_status='Not listed',history_n=6,minutes=30,starter_confirmed=True)
    return dict(row,**kw)

def test_no_boost_and_monotonic():
    for lg in ['nba','nhl','nfl']:
        ps=[probability(i/100,lg,'player_rebounds') for i in range(101)]
        assert all(p<=i/100 for i,p in enumerate(ps))
        assert ps==sorted(ps)

@pytest.mark.parametrize('raw',[None,float('nan'),float('inf'),-1,1.1])
def test_bad_probabilities(raw):assert probability(raw,'nba','player_points') is None

def test_quarantined_tails_and_market_disagreement():
    assert probability(.99,'nfl','player_rush_yds')<.8
    assert probability(.99,'nhl','player_shots_on_goal')<=.69
    assert probability(.99,'nba','player_points')<.8
    assert probability(.99,'nba','player_rebounds',ask=.6)==pytest.approx(.63)
    assert probability(.99,'nfl','player_anytime_td') is None

@pytest.mark.parametrize('patch,reason',[
    ({'start_utc':NOW.isoformat()},'not_verified_pregame'),
    ({'state':'in'},'not_verified_pregame'),
    ({'injury_status':'Questionable'},'injury_unresolved'),
    ({'injuries_at':(NOW-timedelta(hours=2)).isoformat()},'injury_stale_or_missing'),
    ({'generated':(NOW-timedelta(hours=49)).isoformat()},'projection_stale_or_missing'),
    ({'captured_at':(NOW+timedelta(seconds=1)).isoformat()},'quote_stale_or_missing'),
    ({'starter_confirmed':None},'starter_unconfirmed'),
    ({'history_n':2},'insufficient_role_history'),
    ({'history_n':None},'insufficient_role_history'),
    ({'minutes':None},'low_minutes'),
    ({'minutes':18},'low_minutes'),
    ({'blowout_spread':-13},'blowout_spread_12plus')])
def test_fail_closed(patch,reason):
    assert eligible(candidate(),NOW)['eligible']
    assert reason in eligible(candidate(**patch),NOW)['reasons']

def test_dabble_and_dk_constraints():
    a=dict(player_key='a',team='CHI',market='player_points',selection='over',board_verified=True,p=.85,league='nba')
    b=dict(a,player_key='b')
    assert validate_slip([a,b],'Dabble')==['multiple_points_same_team']
    assert 'duplicate_player' in validate_slip([a,a],'Dabble')
    assert 'td_must_be_more' in validate_slip([dict(a,market='anytime_td',selection='under')],'Dabble')
    assert 'dk_yardage_below_20' in validate_slip([dict(a,league='nfl',market='player_rush_yds',threshold=10)],'DK')
    assert 'board_unverified' in validate_slip([dict(a,board_verified=False)],'DK')

"""Meaningful settlement, chronology and live-offer admission checks."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from datetime import datetime,timezone,timedelta
import numpy as np
import pytest
from common import kalshi_cost,bucket_support
from distributions import masses
from features import Context,canonicalize_nfl_teams
from games import GameState
from scorer import matches_dabble,market_event,normalized_kalshi,policy,scheduled_rest
from dabble_td import parse_anytime


@pytest.mark.parametrize('kind',['count','residual','bernoulli'])
def test_cdf_settlement_and_monotonicity(kind):
    art=dict(kind=kind,alpha=.2,residuals=np.linspace(-5,5,1001),calibration=[.8,.2])
    mean=.37 if kind=='bernoulli' else 3.
    last=1.
    for line in np.arange(-1,10,.5):
        o,u,p=masses(mean,line,art)
        assert 0<=o<=1 and 0<=u<=1 and 0<=p<=1
        assert float(o+u+p)==pytest.approx(1.)
        assert o<=last+1e-12
        if not float(line).is_integer():assert p==0
        last=o


def test_n_plus_off_by_one_and_integer_void():
    art=dict(kind='count',alpha=0.,residuals=None,calibration=[1.,0.])
    from scipy.stats import poisson
    assert masses(2.,1.5,art)[0]==pytest.approx(poisson.sf(1,2))
    assert masses(2.,2.,art)[2]==pytest.approx(poisson.pmf(2,2))


def test_td_is_bernoulli_not_poisson_scoring_count():
    art=dict(kind='bernoulli',calibration=[1.,0.])
    assert masses(.4,.5,art)[0]==pytest.approx(.4)
    assert masses(.4,1.5,art)[0]==0


def test_exposure_variance_is_integrated_without_changing_expected_rate():
    art=dict(kind='count',alpha=0.,calibration=[1.,0.],exposure_mixture=True,default_exposure_cv=.2)
    # Higher exposure variance increases the extreme upper tail at the same mu.
    low=masses(2.,7.5,art,exposure_cv=.02)[0]
    high=masses(2.,7.5,art,exposure_cv=.4)[0]
    assert high>low
    assert sum(float(masses(2.,k+.5,art,exposure_cv=.4)[0]) for k in range(50))==pytest.approx(2.,abs=1e-6)
    for line in [0.,.5,1.,1.5,2.]:
        assert sum(masses(2.,line,art,exposure_cv=.4))==pytest.approx(1.)


def test_earlier_date_only_and_batched_player_updates():
    s=Context('nhl')
    a=dict(pid='1',team='BOS',opp='FLA',pos='F',home=True,date='2026-10-30',gid='a',
           season=2026,exposure=20.,pp=3.,partners=[],y={'player_points':2.},
           team_context=dict(sf=30,sa=25,gf=4,ga=2,saves=23,shots=25))
    pre=s.make(a,'player_points')
    assert np.isnan(pre['recent3'])
    s.update([a])
    with pytest.raises(ValueError):s.make(a,'player_points')
    future=dict(a,date='2026-10-31',y={'player_points':999})
    x=s.make(future,'player_points');future['y']['player_points']=-999
    assert s.make(future,'player_points')['recent3']==x['recent3']==2
    assert x['b2b']==1 and x['pp3']==3.


def test_missing_pp_is_not_observed_zero():
    s=Context('nhl')
    r=dict(pid='1',team='A',opp='B',pos='F',home=True,date='2026-10-01',gid='1',season=2026,
           exposure=15.,pp=None,y={'player_points':0},partners=[],team_context={})
    s.update([r]);x=s.make(dict(r,date='2026-10-02'),'player_points')
    assert np.isnan(x['pp3']) and x['pp_missing']==1


def test_game_target_outcomes_do_not_enter_features():
    s=GameState('cfb')
    g=dict(gid='1',date='2025-10-01',season=2025,home='A',away='B',home_score=30,away_score=20,h1_home=17,h1_away=7)
    x=s.make(g)['x'];g['home_score']=99
    assert s.make(g)['x']==x
    s.update([g])
    with pytest.raises(ValueError):s.make(g)
    assert s.make(dict(g,date='2025-10-02'))['h1_total']==24


def event():
    return dict(sport='nhl',date='2026-11-04',event_id='1',start_utc='2026-11-05T00:00:00Z',
                home='FLA',away='CHI',home_displayName='Florida Panthers',away_displayName='Chicago Blackhawks',
                home_location='Florida',away_location='Chicago',home_abbreviation='FLA',away_abbreviation='CHI')


def test_exact_event_matching_and_no_date_rollover_guess():
    e=event();b=dict(league='nhl',start_utc=e['start_utc'],game='Chicago Blackhawks @ Florida Panthers')
    assert matches_dabble(b,e)
    assert not matches_dabble(dict(b,game='Florida Panthers @ Chicago Blackhawks'),e)
    m=dict(ticker='KXNHLTOTAL-26NOV04CHIFLA-4',series='KXNHLTOTAL',event_title='Chicago vs Florida: Total Goals')
    assert market_event(m,[e])==e
    assert market_event(dict(m,ticker='KXNHLTOTAL-26NOV03CHIFLA-4'),[e]) is None
    assert market_event(m,[e,dict(e,event_id='2')]) is None


def test_away_puck_line_has_correct_sign_and_no_reversal():
    e=event();m=dict(ticker='KXNHLSPREAD-26NOV04CHIFLA-CHI2',series='KXNHLSPREAD',
                     floor_strike=1.5,title='Chicago wins by over 1.5 goals',
                     rules_primary='If Chicago wins by over 1.5 goals, then Yes.',yes_ask_dollars='.22',no_ask_dollars='.8')
    n=normalized_kalshi(m,e)
    assert n['line']==-1.5 and n['yes_direction']=='Less'
    assert normalized_kalshi(dict(m,rules_primary='Exactly two goals'),e) is None


def test_kalshi_fee_rounding_and_invalid_price():
    assert kalshi_cost(.5)==pytest.approx(.5175)
    assert kalshi_cost(.9)==pytest.approx(.9063)
    with pytest.raises(ValueError):kalshi_cost(float('nan'))


def test_stale_quote_unavailable_goalie_and_unpriced_dabble_abstain():
    now=datetime(2026,11,4,12,tzinfo=timezone.utc)
    row=dict(sport='nhl',venue='Dabble',market='player_saves',player='Goalie',date='2026-11-04',
             model_p=.68,side='More',validation_side='More',line=24.5,effective_line=24.5,
             validated_line_range=[19.5,29.5],start_utc=(now+timedelta(hours=5)).isoformat(),
             captured_at=(now-timedelta(hours=1)).isoformat(),context={})
    r=policy(row,{},now,None,1.)
    assert not r['eligible_for_daily_build']
    assert 'starting goalie unconfirmed' in r['exclusions']
    assert 'entry-specific Dabble break-even not supplied' in r['exclusions']
    assert any('older than 30' in x for x in r['exclusions'])


def test_precomputed_support_cannot_consume_future_outcomes():
    now=datetime(2026,11,4,12,tzinfo=timezone.utc)
    row=dict(sport='nhl',venue='Kalshi',market='TOTAL',date='2026-11-04',model_p=.87,ask=.8,home='A',away='B',
             validation_side='More',side='Yes',line=3.5,effective_line=3.5,validated_line_range=[3.5,7.5],
             start_utc=(now+timedelta(hours=5)).isoformat(),captured_at=now.isoformat())
    table={'|'.join(map(str,['TOTAL','More',f,3.5,17])):dict(supported=True,max_outcome_date='2026-11-05') for f in [2025,2026]}
    result=policy(row,{'__precomputed__':table},now,None,1.)
    assert not result['calibration_supported']


def test_goal_less_cannot_be_synthesized_from_complement_probability():
    now=datetime(2026,11,4,12,tzinfo=timezone.utc)
    row=dict(sport='nhl',venue='Dabble',market='player_goals',player='Skater',date='2026-11-04',
             model_p=.7,side='Less',validation_side='Less',effective_line=.5,line=.5,
             validated_line_range=[.5,1.5],start_utc=(now+timedelta(hours=5)).isoformat(),
             captured_at=now.isoformat(),offered_more=True,offered_less=False,context={})
    result=policy(row,{},now,.6,1.)
    assert 'requested Dabble side is unavailable or unverified' in result['exclusions']
    assert not result['screen_passes']


def test_public_anytime_td_is_parsed_separately_from_passing_tds():
    e=dict(id='g',name='Away @ Home',advertisedStart='2026-11-06T01:15Z',
           markets=[dict(id='td',resultingType='anytime-touchdown',status='open'),
                    dict(id='pass',resultingType='passing-touchdowns',status='open')],
           selections=[dict(id='a',name='Runner anytime-touchdown 0.5 over'),dict(id='b',name='Runner anytime-touchdown 0.5 under'),
                       dict(id='c',name='Quarterback passing-touchdowns 0.5 over')],
           prices=[dict(selectionId='a',marketId='td',price=2.),dict(selectionId='b',marketId='td',price=2.),
                   dict(selectionId='c',marketId='pass',price=2.)])
    rows=parse_anytime(dict(data=[e]))
    assert len(rows)==1 and rows[0]['player']=='Runner' and rows[0]['stat']=='anytime_td'
    assert rows[0]['over'] and rows[0]['under']
    # Actual availability is retained by the parser; issuance policy enforces
    # TD More-only separately, even when the source happens to expose Under.


def test_known_future_game_counts_for_back_to_back_without_fake_stats():
    events=[dict(sport='nhl',date='2026-11-04',home='CHI',away='FLA'),
            dict(sport='nhl',date='2026-11-05',home='TBL',away='CHI')]
    assert scheduled_rest('nhl','CHI','2026-11-05',events,'2026-11-02')==1
    assert scheduled_rest('nhl','CHI','2026-11-04',events,'2026-11-02')==2
    events[0]['status']='STATUS_POSTPONED'
    assert scheduled_rest('nhl','CHI','2026-11-05',events,'2026-11-02')==3


def test_nfl_aliases_keep_served_team_history_instead_of_defaulting_rest():
    r=dict(pid='1',team='LA',opp='JAC',pos='WR',home=True,date='2026-11-01',gid='g',season=2026,
           exposure=45,snap_share=.8,team_plays=63,volume={},y={'player_receptions':5})
    canonicalize_nfl_teams([r]);s=Context('nfl');s.update([r])
    q=dict(r,team='LAR',opp='JAX',date='2026-11-05',y={})
    assert s.make(q,'player_receptions')['rest']==4
    assert s.make(q,'player_receptions')['team_plays']==63

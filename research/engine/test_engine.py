"""Physical identities, settlement, uncertainty, replay timing and cache integrity."""
from dataclasses import replace
import numpy as np
import pytest

from . import Game, Player, Engine, Leg
from .api import Simulation
from .sources import PriorState, with_projection


def fixture(sport='nba'):
    football = sport in ('nfl','cfb')
    mu = 3.2 if sport=='nhl' else 26 if football else 112 if sport=='nba' else 73
    pace = 1 if sport=='nhl' else 65 if football else 100 if sport=='nba' else 68
    players = tuple(Player(t+str(i),t,'Player '+t+str(i),32 if sport=='nba' else 18,
        dict(points=.6,rebounds=.2,assists=.12,threes=.07,sog=.13,
             pass_yds=12 if i==0 else 0,reception_yds=3 if i else 0,receptions=.25 if i else 0,rush_yds=.8),
        play_probability=0 if i==4 else 1,starter=i<3) for t in ('H','A') for i in range(5))
    return Game('test',sport,'H','A','2026-11-05T00:00:00Z','2026-11-04T10:00:00Z','2026-11-03',
        mu,mu-.3,players,pace=pace,score_sd=1.8 if sport=='nhl' else 11.5)


@pytest.mark.parametrize('sport',['nba','ncaab','nhl','nfl','cfb'])
def test_joint_invariants(sport):
    game=fixture(sport); engine=Engine([game],simulations=2000)
    stat='sog' if sport=='nhl' else 'receptions' if sport in ('nfl','cfb') else 'points'
    legs=[Leg('prop','over',1.5,player_id='H0',stat=stat),Leg('prop','over',3.5,player_id='H0',stat=stat)]
    p=engine.price('test',legs)
    assert p['joint_p'] == p['marginals'][1]['p']
    p=engine.price('test',[legs[0],Leg('prop','under',1.5,player_id='H0',stat=stat)])
    assert p['joint_p'] == 0
    p=engine.price('test',[legs[0],legs[0]])
    assert p['joint_p'] == p['marginals'][0]['p']
    assert p['promoted'] is False and p['certified'] is False
    sim=engine.simulate('test')
    assert np.all(sim.scores>=0)
    for m in p['marginals']:
        assert abs(sum(m[k] for k in ['p_win','p_loss','p_push','p_void'])-1)<1e-12
    assert engine.price('test',[Leg('prop','over',1.5,player_id='H4',stat=stat)])['marginals'][0]['p_void']==1


@pytest.mark.parametrize('sport',['nba','ncaab'])
def test_basketball_conservation(sport):
    s=Engine([fixture(sport)],simulations=2000).simulate('test')
    duration=48 if sport=='nba' else 40
    for k,t in enumerate(('H','A')):
        ids=[t+str(i) for i in range(5)]+['__other__:'+t]
        np.testing.assert_array_equal(sum(s.players[p]['points'] for p in ids),s.scores[:,k])
        np.testing.assert_allclose(sum(s.opportunities[p] for p in ids),5*duration)
        for p in ids:
            v=s.players[p]
            np.testing.assert_array_equal(v['pra'],v['points']+v['rebounds']+v['assists'])
            np.testing.assert_array_equal(v['points'],3*v['threes']+2*v['twos']+v['free_throws'])
    assert np.all(s.scores[:,0]!=s.scores[:,1])


def test_football_yards_and_tds_conserved():
    s=Engine([fixture('nfl')],simulations=2000).simulate('test')
    for t in ('H','A'):
        ids=[t+str(i) for i in range(5)]+['__other__:'+t]
        for a,b in [('pass_yds','reception_yds'),('pass_tds','reception_tds'),('pass_completions','receptions')]:
            np.testing.assert_array_equal(sum(s.players[p][a] for p in ids),sum(s.players[p][b] for p in ids))
        np.testing.assert_array_equal(sum(s.players[p]['touchdowns'] for p in ids),s.latents['drives'][t]['touchdowns'])
        for pid in ids:
            p=s.players[pid]
            assert np.all(p['receptions']>=p['reception_tds'])
            assert np.all(p['targets']>=p['receptions'])
            assert np.all(p['pass_attempts']>=p['pass_completions'])
            assert np.all(p['pass_completions']>=p['pass_tds'])
            assert np.all(p['rush_attempts']>=p['rush_tds'])
            assert np.all((p['receptions']>0)|(p['reception_yds']==0))


def test_hockey_goal_budget():
    s=Engine([fixture('nhl')],simulations=2000).simulate('test')
    for k,t in enumerate(('H','A')):
        ids=[t+str(i) for i in range(5)]+['__other__:'+t]
        goals=sum(s.players[p]['goals'] for p in ids)
        assert np.all(goals<=s.scores[:,k])
        assert np.all(s.scores[:,k]-goals<=1)
        assert np.all(sum(s.players[p]['assists'] for p in ids)<=2*goals)
        for p in ids:
            assert np.all(s.players[p]['goals']<=s.players[p]['sog'])


def test_integer_settlement_and_binary_rungs():
    game=fixture();s=Simulation(game,1000,123)
    pid='H0';v=s.players[pid]['points']
    for side in ('over','under'):
        p=s.price([Leg('prop',side,10,player_id=pid,stat='points')])['marginals'][0]
        assert p['p_push']==float((v==10).mean())
    r=s.price([Leg('prop','over',10,player_id=pid,stat='points',inclusive=True,binary=True),
               Leg('prop','under',10,player_id=pid,stat='points',binary=True)])
    assert sum(x['p'] for x in r['marginals'])==1


def test_parameter_uncertainty_widens_scores():
    g=replace(fixture(),rating_sd=12.,pace_cv=.12)
    a=Simulation(g,10000,123,True);b=Simulation(g,10000,123,False)
    assert a.scores.sum(1).var()>1.5*b.scores.sum(1).var()


def test_cache_is_leg_order_independent_and_read_only():
    e=Engine([fixture()],simulations=1000)
    a=Leg('total','over',220.5);b=Leg('moneyline','home')
    assert e.price('test',[a,b])['joint_p']==e.price('test',[b,a])['joint_p']
    with pytest.raises(ValueError):
        e.simulate('test').scores[0,0]=0
    e.register(replace(fixture(),home_mean=140.))
    assert e.simulate('test').scores[:,0].mean()>135


def test_leakage_and_invalid_inputs_fail_closed():
    g=fixture()
    with pytest.raises(ValueError): replace(g,as_of=g.start_utc)
    with pytest.raises(ValueError): replace(g,features_asof='2026-11-05')
    with pytest.raises(ValueError): Leg('total','yes',220.)
    with pytest.raises(ValueError): replace(g,players=g.players+(g.players[0],))
    with pytest.raises(KeyError): Engine().price('missing',[Leg('moneyline','home')])
    with pytest.raises(ValueError): Engine([g]).price('test',[Leg('prop','over',10,player_id='missing',stat='points')])
    with pytest.raises(ValueError): with_projection(g,dict(generated='2026-11-06T00:00:00Z',date='2026-11-04'))
    with pytest.raises(NotImplementedError): Engine([replace(g,sport='mlb')]).simulate('test')


def test_prior_state_uses_no_current_result_or_participants():
    state=PriorState('nba')
    row=dict(gid='g',sport='nba',date='2026-11-04',season=2026,home='H',away='A',home_score=110,away_score=80)
    a=state.build(row);b=state.build(dict(row,home_score=200,away_score=5))
    assert a==b and not a.players
    state.update(row,[])
    # Even accidental same-day update cannot change this date's features.
    assert state.build(row)==a


def test_every_rung_surface_and_builder_gate():
    from .builders import price_groups
    e=Engine([fixture()],simulations=1000)
    before=e.simulate('test')
    surface=e.market_surface('test')
    assert e.simulate('test') is before
    entry=surface['player']['H0']['points']
    j=entry['lines'].index(10)
    p=before.price([Leg('prop','over',10,player_id='H0',stat='points')])['marginals'][0]
    assert abs(entry['over'][j]-p['p'])<1e-12
    for entry in [surface['total'],surface['team_total']['H'],surface['player']['H4']['points']]:
        assert np.allclose(np.array(entry['over'])+entry['under']+np.array(entry['push'])+entry['void'],1.)
    rows=[dict(game_id='test',leg=Leg('total','over',200.5)),
          dict(game_id='test',leg=Leg('total','over',220.5))]
    with pytest.raises(ValueError): price_groups(e,rows)
    p=price_groups(e,rows,require_certified=False)
    assert p['joint_p']==e.price('test',[rows[1]['leg']])['joint_p']

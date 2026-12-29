"""Settlement, temporal safety, exposure hierarchy and abstention regressions."""
from datetime import datetime,timezone
import numpy as np
import pytest
from models.sport_priors.core import State,build,masses,fit_cdf,transform
from models.sport_priors.validation import kalshi_cost,validation_index
from models.sport_priors.candidates import make_candidate,warm,player_pool


def row(day='2026-10-10',season=2026,pid='1',value=3.,exposure=20.):
    return dict(pid=pid,name='Test Skater',team='TOR',opp='MTL',pos='F',date=day,season=season,
                gid='g'+day,exposure=exposure,exposure_missing=False,home=True,y={'player_shots_on_goal':value})


def artifact():
    return dict(count=True,alpha=.15,calibration=[.6,-.15],training_cutoff='2023-12-31',calibration_cutoff='2024-12-31')


def test_prior_seasons_survive_and_prevent_league_mean_reset():
    state=State('nhl')
    for j in range(10):
        state.update_batch([row(f'2025-10-{j+1:02d}',2025,value=5.)])
    f=state.make(row(), 'player_shots_on_goal')
    assert f['n_current']==0 and f['n_last']==10
    assert f['mean']>4.5 and f['projected_exposure']>19


def test_career_and_role_priors_exist_for_rookie():
    state=State('nhl')
    state.update_batch([row('2024-10-01',2024,value=4.)])
    veteran=state.make(row(),'player_shots_on_goal')
    rookie=state.make(row(pid='rookie'),'player_shots_on_goal')
    assert veteran['n_last']==0 and veteran['n_career']==1
    assert rookie['cold_start'] and rookie['archetype_rate']==pytest.approx(.2)
    assert rookie['mean']>0


def test_current_game_outcomes_and_minutes_cannot_change_features():
    history=[row('2025-10-01',2025),row('2026-10-01',2026)]
    a,_=build(history+[row(value=0.,exposure=1.)],'nhl')
    b,_=build(history+[row(value=999.,exposure=65.)],'nhl')
    for key in ('mean','projected_exposure','last_season_rate','career_rate','n_current'):
        assert a[-1][key]==b[-1][key]
    assert a[-1]['features_asof']<'2026-10-10'


def test_date_batch_blocks_same_day_opponent_leakage():
    rows=[row('2025-10-01',2025),row(pid='1',value=100),row(pid='2',value=0)]
    a,_=build(rows,'nhl')
    b,_=build(rows[:1]+[row(pid='2',value=900),row(pid='1',value=0)],'nhl')
    assert {r['pid']:r['mean'] for r in a[-2:]}=={r['pid']:r['mean'] for r in b[-2:]}
    state=warm(rows,'nhl','2026-10-10')
    assert state.asof=='2025-10-01'
    with pytest.raises(ValueError):state.make(row('2025-10-01',2025),'player_shots_on_goal')


def test_snap_projection_is_prior_only_and_team_plays_are_not_multiplied_by_roster_size():
    state=State('nfl')
    r=dict(row('2025-10-01',2025),pos='WR',snap_share=.8,team_plays=60.,exposure=48.,y={'player_receptions':5.})
    state.update_batch([r,dict(r,pid='2',snap_share=.2,exposure=12.)])
    query=dict(r,date='2026-10-10',season=2026,snap_share=0.,exposure=0.)
    f=state.make(query,'player_receptions')
    assert 0<f['projected_snap_share']<1 and f['projected_exposure']>0
    assert state.plays['TOR']==[60.]


def test_count_calibration_preserves_mass_and_monotonic_survival():
    art=artifact()
    lines=np.arange(0.,12.,.5)
    over,under,push=masses(3.,lines,art)
    assert np.all(np.diff(over)<=1e-12)
    assert np.allclose(over+under+push,1.)
    assert np.all(push[1::2]==0)
    assert transform(0.,art['calibration'])==0 and transform(1.,art['calibration'])==1


def test_yards_retains_negative_outcomes_and_integer_push():
    art=dict(count=False,residuals=[-3.,-1.,0.,1.,3.],calibration=[1.,0.])
    over,under,push=masses(-2.,-2.,art)
    assert 0<over<1 and 0<under<1 and push>0
    assert float(over+under+push)==pytest.approx(1.)


def test_calibration_reduces_overconfidence_without_reversing_order():
    p=np.tile([.95,.85,.75,.65],100)
    y=np.tile([1,0,1,0],100)
    co=fit_cdf(p,y)
    assert co[0]>0
    assert np.all(np.diff(transform(np.linspace(0,1,100),co))>=0)
    assert transform(.95,co)<.95


def test_fees_are_costs_not_probability_haircuts():
    assert kalshi_cost(.5)==pytest.approx(.52)
    assert kalshi_cost(.5,100)==pytest.approx(.5175)
    with pytest.raises(ValueError):kalshi_cost(1.)


def candidate(venue='Kalshi',**changes):
    feature=dict(State('nhl').make(row(),'player_shots_on_goal'),sport='nhl')
    offer=dict(name='Test Skater',market='player_shots_on_goal',venue=venue,side='yes',threshold=2,
               event_id='game',start_utc='2026-11-04T00:00:00Z',captured_at='2026-11-03T12:00:00Z',ask=.4)
    offer.update(changes)
    return make_candidate(feature,offer,artifact(),{}, {},datetime(2026,11,3,12,tzinfo=timezone.utc))


def test_n_plus_settles_at_n_minus_half_and_never_invents_price_evidence():
    c=candidate()
    assert c['effective_line']==1.5
    assert c['calibrated_p']==pytest.approx(masses(c['mean'],1.5,artifact())[0])
    assert c['push_p']==0 and not c['flagged'] and not c['price_edge_proven']


def test_dabble_integer_line_exposes_push_and_requires_entry_repricing():
    c=candidate('Dabble',threshold=None,line=2.,side='under')
    assert c['push_p']>0 and not c['flagged']
    assert 'integer-line void requires entry repricing' in c['abstention_reasons']
    assert c['break_even_after_cost'] is None


def test_rejects_artifact_trained_after_target_date():
    f=dict(State('nhl').make(row(),'player_shots_on_goal'),sport='nhl')
    art=dict(artifact(),calibration_cutoff='2027-01-01')
    with pytest.raises(ValueError):
        make_candidate(f,dict(venue='Kalshi',line=.5),art,{}, {},datetime.now(timezone.utc))


def test_exact_line_separate_seasons_required_for_calibration_proof():
    vals=[dict(p=.8,y=int(i%5!=0),gid=str(i),line=1.5,season=2025) for i in range(400)]
    index=validation_index(vals)
    assert index[(1.5,2025,'over',8)]['proven']
    c=candidate()
    assert not c['calibration_proven']


def test_normalized_name_collision_is_not_silently_overwritten():
    state=State('cfb')
    state.update_batch([row(pid='1'),row(pid='2')])
    pool=player_pool(state,'cfb',[dict(event_id='x',start_utc='2026-11-04T00:00:00Z',home='TOR',away='MTL')])
    assert pool=={}

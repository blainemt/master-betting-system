"""Nontrivial chronology, identity, probability and paired-inference checks."""
import copy
import importlib.util
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import nbinom

from engine.matchup.nba_granular import State,Decayed,implied_total,shifted_probability,tail


def row(day,pid='1',team='A',opponent='B',starter=1,minutes=30,points=20):
    return dict(date=day,start=day+'T18:00:00+00:00',gid=day,pid=pid,name=pid,team=team,opponent=opponent,
        venue='A',home=team=='A',position='G',starter=starter,minutes=minutes,points=points,
        rebounds=5.,assists=7.,threes=2.,pra=points+12.,fga=15.,fgm=7.,tpa=6.,fta=4.,pf=2.,
        blocks=0.,orb=1.,turnovers=2.)


def build_state():
    state=State()
    for i in range(1,8):
        day=f'2026-10-{i:02d}'
        batch=[row(day),row(day,'2','B','A',starter=0,minutes=20,points=10)]
        features={(r['gid'],r['pid']):f for r in batch if (f:=state.make(r['pid'],r['team'],r['opponent'],r['home'],day)) is not None}
        state.update_day(batch,features)
    return state


def test_all_same_day_rows_embargoed():
    state=build_state()
    with pytest.raises(AssertionError):state.make('1','A','B',True,'2026-10-07')
    with pytest.raises(AssertionError):state.update_day([row('2026-10-07')],{})


def test_target_starter_minutes_and_position_are_not_feature_inputs():
    a=build_state();b=copy.deepcopy(a)
    target=row('2026-10-08',starter=0,minutes=2,points=0)
    # Features are requested by identity, event teams and decision day only.
    f=a.make(target['pid'],target['team'],target['opponent'],target['home'],target['date'])
    target.update(starter=1,minutes=60,points=100,position='C')
    g=b.make(target['pid'],target['team'],target['opponent'],target['home'],target['date'])
    assert f==g
    assert f['prior_date']<'2026-10-08' and f['asof']<'2026-10-08'


def test_future_labels_and_order_do_not_change_earlier_features():
    a=build_state();b=build_state()
    f=copy.deepcopy(a.make('1','A','B',True,'2026-10-08'))
    # Preserve pregame snapshots before seeing either target/future label.
    g=copy.deepcopy(b.make('1','A','B',True,'2026-10-08'))
    a.update_day([row('2026-10-08',minutes=1,points=0),row('2026-10-08','2','B','A')],{})
    b.update_day([row('2026-10-08','2','B','A'),row('2026-10-08',minutes=48,points=80)],{})
    assert f==g
    assert f['mu']!=a.make('1','A','B',True,'2026-10-09')['mu']


def test_trade_has_no_target_roster_hindsight():
    state=build_state()
    assert state.make('1','C','B',True,'2026-10-08') is None


def test_decay_and_neutral_shrinkage():
    s=Decayed(2,45.)
    assert np.array_equal(s.at('missing','2026-01-01'),[0,0])
    s.add('x','2026-01-01',[10,20])
    assert np.allclose(s.at('x','2026-02-15'),[5,10])
    state=build_state();f=state.make('1','A','unknown',False,'2026-10-08')
    assert all(abs(r[0])<1e-12 and abs(r[1])<1e-12 for r in f['x'])


@pytest.mark.parametrize('group',('role_defense','style_interaction','opportunity','foul_exposure','rotation_distribution','schedule_interaction','archetype_history','combined','minutes_mixture','rim_matchup','perimeter_matchup','shot_location_combined'))
def test_default_off_is_exact_identity(monkeypatch,group):
    monkeypatch.delenv('NBA_MATCHUP_N_'+group.upper(),raising=False)
    assert shifted_probability(.932,20,15.5,'points','under',group,.15,([5,30],[.4,.6]))==.932


def test_tails_condition_integer_push():
    p=tail(10,10,'points');d=nbinom(2,2/12)
    assert p==pytest.approx(d.sf(10)/(1-d.pmf(10)))


def test_more_less_offsets_complement(monkeypatch):
    monkeypatch.setenv('NBA_MATCHUP_N_ROLE_DEFENSE','1')
    more=shifted_probability(.35,20,15.5,'points','over','role_defense',.1)
    less=shifted_probability(.65,20,15.5,'points','under','role_defense',.1)
    assert more+less==pytest.approx(1)
    assert more>.35


def test_mixture_degenerate_equals_reference(monkeypatch):
    monkeypatch.setenv('NBA_MATCHUP_N_MINUTES_MIXTURE','1')
    assert shifted_probability(.93,15,30.5,'points','under','minutes_mixture',mixture=([30,30],[.5,.5]))==pytest.approx(.93)


def test_mixture_conserves_mean_and_normalizes():
    f=build_state().make('1','A','B',True,'2026-10-08')
    values,weights=f['mixture']
    assert sum(weights)==pytest.approx(1)
    assert all(v>0 for v in values) and all(w>0 for w in weights)


def test_implied_total_home_sign():
    assert implied_total(230,-8,True)==119
    assert implied_total(230,-8,False)==111
    assert implied_total(230,8,True)==111


def test_cluster_bootstrap_duplicates_do_not_add_independence():
    from scripts.matchup_N_run import cluster_ci
    a=cluster_ci(['a','a','b','b'],[1.,3.,-1.,1.])
    b=cluster_ci(['a','a','b','b']*3,[1.,3.,-1.,1.]*3)
    assert np.allclose(a,b)
    assert cluster_ci(['a']*100,[1.]*100) is None


def test_shot_location_requires_explicit_evidence():
    from engine.matchup.nba_pbp import shot_location
    assert shot_location(dict(shootingPlay=True,pointsAttempted=2,text='makes 3-foot shot'))=='rim'
    assert shot_location(dict(shootingPlay=True,pointsAttempted=2,text='makes 15-foot shot'))=='two_other'
    assert shot_location(dict(shootingPlay=True,pointsAttempted=2,text='makes dunk'))=='rim'
    assert shot_location(dict(shootingPlay=True,pointsAttempted=2,text='makes shot'))=='unknown_two'
    assert shot_location(dict(shootingPlay=True,pointsAttempted=3,text='makes shot'))=='three'
    assert shot_location(dict(shootingPlay=True,pointsAttempted=1,text='free throw')) is None


def test_q1_lineup_conflict_fails_closed():
    from engine.matchup.nba_pbp import q1_stints
    rows=[row('2026-10-01',str(i),team=t,opponent='B' if t=='A' else 'A') for t,start in [('A',1),('B',11)] for i in range(start,start+5)]
    play=dict(period={'number':1},clock={'displayValue':'11:00'},type={'text':'Substitution'},participants=[{'athlete':{'id':'2'}},{'athlete':{'id':'1'}}])
    assert q1_stints(dict(plays=[play]),rows)['reason']=='sub_lineup_conflict'


def test_q1_pair_exposure_is_exact_and_periods_do_not_cross():
    from engine.matchup.nba_pbp import q1_stints
    rows=[row('2026-10-01',str(i),team=t,opponent='B' if t=='A' else 'A') for t,start in [('A',1),('B',11)] for i in range(start,start+5)]
    plays=[dict(period={'number':1},clock={'displayValue':'0.0'},type={'text':'End Period'}),
           dict(period={'number':2},clock={'displayValue':'0:00'},type={'text':'End Period'})]
    q=q1_stints(dict(plays=plays),rows)
    assert q['valid'] and all(p['minutes']==pytest.approx(12) for p in q['pairs'])
    assert sum(p['minutes'] for p in q['pairs'] if p['pid']=='1')==pytest.approx(48)


def test_q1_scoreboard_is_independent_crosscheck():
    from engine.matchup.nba_pbp import q1_stints
    rows=[row('2026-10-01',str(i),team=t,opponent='B' if t=='A' else 'A') for t,start in [('A',1),('B',11)] for i in range(start,start+5)]
    summary=dict(plays=[dict(period={'number':1},clock={'displayValue':'0.0'},type={'text':'End Period'})],
                 header={'competitions':[{'competitors':[{'team':{'displayName':'A'},'linescores':[{'displayValue':'2'}]}]}]})
    assert q1_stints(summary,rows)['reason']=='q1_scoreboard_mismatch'


def test_shot_matchup_missing_pbp_is_neutral():
    f=build_state().make('1','A','B',True,'2026-10-08')
    assert all(all(v==0 for v in x[24:30]) for x in f['x'])


def rotation_state():
    from engine.matchup.nba_rotation import Rotation
    s=Rotation()
    for i in range(1,8):
        day=f'2026-10-{i:02d}';rr=[row(day),row(day,'2',team='A',opponent='B',minutes=25),row(day,'3',team='B',opponent='A')]
        ff={(r['gid'],r['pid']):f for r in rr if (f:=s.make(r['pid'],r['team'],day,{},False))}
        s.update(rr,ff,[])
    return s


def test_announced_out_requires_report_not_target_participation():
    s=rotation_state()
    missing=s.make('1','A','2026-10-08',{},False)
    assert missing['outs']==[] and not any(missing['labels'])
    unknown=s.make('1','A','2026-10-08',{'2':{'status':'Out'}},False)
    assert unknown['outs']==[]
    known=s.make('1','A','2026-10-08',{'2':{'status':'Out'}},True)
    assert known['outs']==['2'] and any(known['labels'])
    assert known['prior_date']<'2026-10-08'
    gtd=s.make('1','A','2026-10-08',{'2':{'status':'Questionable'}},True)
    assert gtd['outs']==[]


def test_named_onoff_requires_earlier_exposure_and_current_out():
    s=rotation_state()
    status={'2':{'status':'Out'}}
    assert s.make('1','A','2026-10-08',status,True)['named_pairs']==0
    s.q1.add(('1','2',True),'2026-10-07',[10,4,2,1,45])
    s.q1.add(('1','2',False),'2026-10-07',[20,8,4,2,45])
    f=s.make('1','A','2026-10-08',status,True)
    assert f['named_pairs']==1 and f['x'][0][5]>0
    no_out=s.make('1','A','2026-10-08',{},True)
    assert no_out['named_pairs']==0 and no_out['x'][0][5]==0


@pytest.mark.parametrize('group',('announced_role_out','q1_onoff_out','rotation_interactions'))
def test_rotation_flags_off_identity(monkeypatch,group):
    from engine.matchup.nba_rotation import apply
    monkeypatch.delenv('NBA_MATCHUP_N_'+group.upper(),raising=False)
    assert apply(.93,15,30.5,'points','under',group,.15)==.93


def final_identity_fixture():
    row=dict(event_id='123',league='nba',completed=0,start_utc='2026-10-30T00:00:00+00:00',home='A',away='B')
    event=dict(id='123',date=row['start_utc'],competitions=[dict(status={'type':{'completed':True}},competitors=[{'homeAway':'home','team':{'displayName':'A'}},{'homeAway':'away','team':{'displayName':'B'}}])])
    summary=dict(header={'id':'123','competitions':[{'status':{'type':{'completed':True}}}]})
    return row,event,summary


def test_public_terminal_override_requires_identity_and_does_not_mutate_row():
    from scripts.matchup_N_late import validate_final_identity
    row,event,summary=final_identity_fixture();before=copy.deepcopy(row)
    assert validate_final_identity(row,event,summary)
    assert row==before and row['completed']==0


@pytest.mark.parametrize('corruption',('time','team','not_final'))
def test_public_terminal_override_rejects_unverified_source(corruption):
    from scripts.matchup_N_late import validate_final_identity
    row,event,summary=final_identity_fixture()
    if corruption=='time':row['start_utc']='2026-10-30T01:00:00+00:00'
    if corruption=='team':row['home']='C'
    if corruption=='not_final':summary['header']['competitions'][0]['status']['type']['completed']=False
    with pytest.raises(AssertionError):validate_final_identity(row,event,summary)

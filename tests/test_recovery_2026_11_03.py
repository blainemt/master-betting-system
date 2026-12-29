"""Recovery safeguards: actual settlement semantics and independent holdouts."""
from copy import deepcopy

import numpy as np
import pytest

from engine import parlay_rules as pr
from engine.recovery_calibration import apply, predict
from models.nba_hierarchical import State
from models.sport_priors.team_scores import panel, masses, calibrated_masses, means
from research.dabble_tracking.grade_dabble import grade_pick


def test_cfb_receiving_yards_uses_exact_final_box_and_side():
    box={'header':{'competitions':[{'status':{'type':{'completed':True}}}]},'boxscore':{'players':[{'statistics':[{
        'name':'receiving','labels':['REC','YDS','TD'],'athletes':[{'athlete':{'id':'1','displayName':'Riley Neer'},'stats':['4','54','0']}]
    }]}]}}
    row=dict(league='cfb',player='Riley Neer',market='reception_yds',line=60.5,side='less')
    assert grade_pick(row,box)['result']=='win'
    assert grade_pick(dict(row,side='more'),box)['result']=='loss'
    assert grade_pick(dict(row,player='Absent Player'),box)['result']=='unresolved'
    box['header']['competitions'][0]['status']['type']['completed']=False
    assert grade_pick(row,box)['result']=='unresolved'


def test_one_game_cap_mixes_prop_and_game_line_without_padding():
    rows=[dict(p=.94,ask=.80,kind='ml',game='one',league='nba'),
          dict(p=.94,ask=.80,kind='prop',game='one',league='nba',player='A',starter=True,in_lineup=True),
          dict(p=.94,ask=.80,kind='ml',game='two',league='nba')]
    result=pr.select(rows,target_payout=5000,stake=1,max_per_game=1,allow_longshot=True)
    assert len(result['legs'])==2
    assert len({pr.normalize(r)['game'] for r in result['legs']})==2
    assert result['feasible'] is False
    assert pr.ticket_reasons(rows,max_per_game=1)
    assert not pr.ticket_reasons(rows,max_per_game=2)
    with pytest.raises(ValueError):pr.select(rows,max_per_game=0)


def test_calibration_requires_completed_evaluation_and_matching_version():
    a=dict(slope=.7,intercept=-.2,clip=.01,status='validated_oos',sport='nba',market='player_points',side='over',venue='Dabble',
           evaluation_through='2026-11-03',supported_model_versions=['v1'])
    kw=dict(sport='nba',market='player_points',side='over',venue='Dabble',model_version='v1')
    assert apply(.9,a,asof='2026-11-03',**kw) is None
    assert apply(.9,a,asof='2026-11-04',**kw)==pytest.approx(predict(.9,a))
    assert apply(.9,a,asof='2026-11-04',**dict(kw,model_version='v2')) is None
    assert apply(.9,a,asof='2026-11-04',**dict(kw,side='under')) is None
    assert predict(.8,a)<predict(.9,a)<predict(1.,a)<1


def test_market_fallback_cannot_become_a_high_confidence_model_leg():
    row=dict(p=.94,ask=.80,kind='ml',game='a',league='nba')
    assert pr.admit(row)[0]
    assert not pr.admit(dict(row,probability_source='market-implied fallback: no exact model'))[0]
    assert not pr.admit(dict(row,prob_source='market'))[0]


def test_inplay_capture_remains_unresolved_and_immutable(tmp_path):
    import json
    from research.catchup_recovery_2026_11_03.grade import Evidence
    e=Evidence(tmp_path)
    path=e.cache/'nhl_1.json'
    body=json.dumps({'header':{'competitions':[{'status':{'type':{'completed':False}}}]}})
    path.write_text(body)
    assert e.get('nhl','1') is None
    assert path.read_text()==body


def test_game_distribution_preserves_pushes_complements_and_team_identity():
    sim=np.array([[3,1],[3,2],[4,3],[2,4]])
    over=masses(sim,'TEAM_TOTAL',3,team='home');under=masses(sim,'TEAM_TOTAL',3,team='home',selection='under')
    assert sum(over.values())==pytest.approx(1)
    assert over['push']>0 and over['win']==under['loss']
    assert masses(sim,'TOTAL',5.5)['push']==0
    assert masses(sim,'TOTAL',4.5)['win']>=masses(sim,'TOTAL',6.5)['win']
    c=calibrated_masses(over,[.7,-.2])
    assert sum(c.values())==pytest.approx(1) and c['push']>=0
    with pytest.raises(ValueError):masses(sim,'TEAM_TOTAL',3,team='unknown')


def test_game_features_exclude_same_day_outcomes():
    games=[dict(gid='1',date='2025-10-01',season=2025,home='A',away='B',home_score=100.,away_score=90.),
           dict(gid='2',date='2025-10-01',season=2025,home='A',away='C',home_score=80.,away_score=70.),
           dict(gid='3',date='2025-10-02',season=2025,home='A',away='D',home_score=110.,away_score=99.)]
    changed=deepcopy(games);changed[0]['home_score']=1000
    a,b=panel(games,'nba'),panel(changed,'nba')
    assert a[0]['x']==b[0]['x'] and a[1]['x']==b[1]['x']
    assert a[2]['x']!=b[2]['x']
    with pytest.raises(ValueError):means(a[0],dict(training_cutoff='2025-10-01'))


def _row(pid,day,minutes=30.,points=30.):
    return dict(pid=pid,name=pid,date=day,gid=pid+day,minutes=minutes,points=points,rebounds=5.,assists=5.,pra=points+10.,
                threes=3.,three_attempts=8.,usage=20.,starter=True,position='G')


def test_tiny_rookie_appearances_have_less_weight_than_full_games():
    a,b=State(),State(prior_policy='minutes')
    for n in range(12):
        for pid in ['peer1','peer2']:
            for s in [a,b]:s.update([_row(pid,f'2025-11-{n+1:02}')])
    for n in range(6):
        for s in [a,b]:s.update([_row('new',f'2026-10-{n+20:02}',minutes=2.,points=8.)])
    x,y=a.project('new','2026-11-03'),b.project('new','2026-11-03')
    assert y['current_equivalent_games']<x['current_equivalent_games']
    assert y['means']['points']<x['means']['points']
    assert y['means']['threes']==pytest.approx(y['means']['three_attempts']*y['three_pct'])


def test_returning_veteran_retains_career_after_missed_season():
    s=State(prior_policy='minutes')
    for n in range(12):
        s.update([_row('returning',f'2024-11-{n+1:02}')])
        s.update([_row('peer',f'2025-11-{n+1:02}')])
    p=s.project('returning','2026-11-03')
    assert p['prior_n']==0 and p['prior_source']=='career_after_missed_season'

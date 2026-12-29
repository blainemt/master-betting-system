"""DEEP research safeguards: time leakage, event dependence and ticket pricing."""
import importlib.util
import sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict
import copy
import numpy as np
import pytest

RUN=Path(__file__).resolve().parents[1]/'research/loop_runs/fix_2026-10-29'
spec=importlib.util.spec_from_file_location('deep_evaluate',RUN/'deep_evaluate.py')
d=importlib.util.module_from_spec(spec);sys.modules['deep_evaluate']=d;spec.loader.exec_module(d)
spec=importlib.util.spec_from_file_location('deep_combos',RUN/'deep_combos.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)


def leg(game,day,player,typ,p=.8,y=1,ask=.8):
    return dict(event_id=game,date=day,player=player,type='nba:'+typ,side='over',p=p,y=y,ask=ask)


def test_game_bootstrap_does_not_treat_repeated_rungs_as_independent():
    a=d.ci([0,1],['g1','g2'])
    b=d.ci([0]*200+[1]*200,['g1']*200+['g2']*200)
    assert a==b
    assert d.ci([1,1,1],['only']*3) is None


def test_covariance_fits_exclude_entire_test_date():
    rows=[]
    for i in range(6):
        rows += [leg(str(i),'2026-10-21','A','floor_points',y=i%2),leg(str(i),'2026-10-21','B','floor_assists',y=i%2)]
    rows += [leg('test','2026-10-22','A','floor_points'),leg('test','2026-10-22','B','floor_assists')]
    changed=copy.deepcopy(rows)
    for r in changed:
        if r['date']=='2026-10-22':r['y']=0
    assert c.prior_covariances(rows)['2026-10-22']==c.prior_covariances(changed)['2026-10-22']
    assert c.prior_covariances(rows)['2026-10-21']=={}


def test_minimum_five_prior_games_and_within_game_repetitions():
    rows=[leg('one','2026-10-21',f'P{i}','floor_points',y=i%2) for i in range(12)]
    rows += [leg('test','2026-10-22','A','floor_points'),leg('test','2026-10-22','B','floor_points')]
    assert c.prior_covariances(rows)['2026-10-22']=={}


def test_prior_boxes_exclude_same_pt_date_and_unfinished_previous_game():
    x=d.FeatureInputs.__new__(d.FeatureInputs);x.boxes=defaultdict(list)
    x.boxes['a']=[dict(date='2026-10-28',start='2026-10-29T04:00:00+00:00'),dict(date='2026-10-29',start='2026-10-29T08:00:00+00:00'),dict(date='2026-10-27',start='2026-10-28T00:00:00+00:00')]
    r=dict(player='A',shown='2026-10-29T09:00:00+00:00',slate='2026-10-29')
    assert x.prior(r)==[x.boxes['a'][-1]]


def test_ticket_game_caps_do_not_confuse_game_totals_with_players():
    a=leg('g1','2026-10-22','TOTAL:over','alt_total')
    b=leg('g2','2026-10-22','TOTAL:over','alt_total')
    assert c.compatible([a],b)
    assert not c.compatible([a],dict(a,side='under'))
    three=[leg('g1','2026-10-22',str(i),'floor_points') for i in range(3)]
    assert not c.compatible(three,leg('g1','2026-10-22','other','floor_points'))


def test_fee_rounding_never_exceeds_budget():
    for n in range(2,51):
        rr=[leg(str(i),'2026-10-22',str(i),'floor_points',ask=.8) for i in range(n)]
        p=c.priced(rr,2.4607465374865223)
        if p:
            assert 0<p['cost']<=1.5
            assert p['fill']>=.0005
            assert p['multiplier']==pytest.approx(p['contracts']/p['cost'])


def test_perfect_small_nearlock_cell_is_not_certified():
    rows=[leg('seed','2026-10-21','A','floor_points',p=.99)]
    rows += [leg(str(i),'2026-10-22',str(i),'floor_points',p=.99) for i in range(10)]
    result=c.nearlocks(rows)
    assert all(r['hit']==1 for r in result)
    assert all(not r['certified97'] for r in result)


def test_exact_display_configuration_uses_same_incumbent_selected_ids():
    r=d.presentation()
    assert r['pass_losses']
    assert not r['exact_configuration_gate']
    for v in r['selection'].values():
        assert v['hit']==v['incumbent_hit']
        assert v['gain_ci95']==[0.,0.]
        assert all(z['ids']==z['incumbent_ids'] for z in v['daily'])

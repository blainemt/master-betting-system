"""Research estimator invariants, independent of mutable live databases."""
import importlib.util
from pathlib import Path
import numpy as np
import pytest

P = Path(__file__).resolve().parents[1]/'research/loop_runs/build_2026-10-29/b6_less_corr.py'
spec = importlib.util.spec_from_file_location('b6_less_corr',P)
b6 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b6)


def leg(pid='a',team='A',stat='points',p=.5,y=1,game='g'):
    return dict(pid=pid,team=team,stat=stat,p=p,y=y,game=game)


def test_relationships_and_missing_identity():
    a=leg()
    assert b6.relation(a,leg(stat='assists'))=='SP'
    assert b6.relation(a,leg(pid='b'))=='TM-S'
    assert b6.relation(a,leg(pid='b',stat='assists'))=='TM-D'
    assert b6.relation(a,leg(pid='b',team='B'))=='OP-S'
    assert b6.relation(a,leg(pid='b',team='B',stat='assists'))=='OP-D'
    assert b6.relation(a,leg(pid='b',team=None))=='UNKNOWN'


def test_adjustment_preserves_probability_bounds_and_independence():
    z=[leg(pid=str(i),p=.9) for i in range(6)]
    assert b6.joint_adjusted(z,{}) == pytest.approx(.9**6)
    assert b6.joint_adjusted(z,{'TM-S':100}) == pytest.approx(.9)
    assert b6.joint_adjusted(z,{'TM-S':.01}) == pytest.approx(.4)


def test_sampling_unique_reproducible_outcome_free():
    a=b6.sample_combos(20,4,'g')
    assert a==b6.sample_combos(20,4,'g')
    assert len(a)==len(set(a))==12
    assert all(len(set(x))==4 and tuple(sorted(x))==x for x in a)
    assert b6.sample_combos(3,2,'g')==[(0,1),(0,2),(1,2)]


def test_pair_joint_lift_and_game_cluster_count():
    rows=[]
    # perfectly dependent balanced outcomes: lift 2, residual corr 1.
    for i in range(8):
        rows += [leg(pid='a',game=str(i),y=i%2),leg(pid='b',game=str(i),y=i%2)]
    r=b6.pair_stats(rows)['TM-S']
    assert r['n_pairs']==r['games']==8
    assert r['joint_lift']==pytest.approx(2)
    assert r['residual_corr']==pytest.approx(1)
    assert r['residual_lift_increment']==pytest.approx(1)
    assert b6.fit_lifts({'TM-S':r})['TM-S']==pytest.approx(1+8/58)


def test_book_nv_requires_matching_line_book_time_and_excludes_venue():
    import json
    q=[dict(book='Book',line=2.5,selection=s,price=-110,captured_at='2026-10-01T00:00:00Z') for s in ('under','over')]
    row=dict(line=2.5,book_prices_json=json.dumps(q))
    assert b6.same_line_nv(row)==pytest.approx(.5)
    q[1]['line']=3.5;row['book_prices_json']=json.dumps(q)
    assert b6.same_line_nv(row) is None
    q[1]['line']=2.5;q[1]['captured_at']='2026-10-02T00:00:00Z';row['book_prices_json']=json.dumps(q)
    assert b6.same_line_nv(row) is None
    for x in q:x.update(book='Dabble',captured_at='2026-10-01T00:00:00Z')
    row['book_prices_json']=json.dumps(q)
    assert b6.same_line_nv(row) is None


def test_seasons_and_cluster_bootstrap():
    assert b6.season('2025-06-01')==2024
    assert b6.season('2025-10-01')==2025
    assert b6.bootstrap([2.,4.],[1,2])==pytest.approx([2.,2.])


def test_cached_espn_nhl_team_join(tmp_path,monkeypatch):
    import json
    folder=tmp_path/'data/raw/nhl_box';folder.mkdir(parents=True)
    payload={'header':{'id':'espn-1','competitions':[{'date':'2026-10-21T23:00Z'}]},
             'boxscore':{'players':[{'team':{'id':'team-1'},'statistics':[
                 {'athletes':[{'athlete':{'id':'player-1','displayName':'Sam Bennett'}}]}]}]}}
    (folder/'espn-1.json').write_text(json.dumps(payload))
    monkeypatch.setattr(b6,'ROOT',tmp_path)
    teams,names,starts=b6.team_maps()
    assert teams['nhl','espn-1','player-1']=='team-1'
    assert names['nhl','espn-1','sambennett']=='player-1'
    assert starts['nhl','espn-1']=='2026-10-21T23:00Z'

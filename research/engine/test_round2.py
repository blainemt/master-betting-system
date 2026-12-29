"""Score-law provenance, physical coherence and chunked precision regressions."""
from dataclasses import replace
import numpy as np
import pytest
from . import Engine, Leg
from .scorelaw import attach
from .test_engine import fixture


@pytest.fixture
def bridge_game(tmp_path,monkeypatch):
    import hashlib,json
    import pandas as pd
    from . import scorelaw
    game=fixture()
    row=dict(sport='nba',gid=game.game_id,date='2026-11-04',home='H',away='A',
        home_mean=120.,away_mean=110.,cov_hh=144.,cov_aa=121.,cov_ha=45.,eligible_oos=True,
        features_asof='2026-11-03',mean_fit_cutoff='2026-10-31',variance_cutoff='2026-11-03')
    monkeypatch.setattr(scorelaw,'ROOT',tmp_path)
    source=tmp_path/'reviewed.parquet';pd.DataFrame([row]).to_parquet(source)
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    inputs=tmp_path/'inputs.json'
    inputs.write_text(json.dumps(dict(sources={str(source.relative_to(scorelaw.ROOT)):
        dict(sha256=sha,source_version='gamelines-rebuild-v2')})))
    monkeypatch.setattr(scorelaw,'INPUTS',inputs)
    return attach(game,row,source=str(source),source_sha256=sha)


def test_bridge_coherent_and_ignores_outcome_columns(bridge_game):
    from .api import Simulation
    g=bridge_game;s=Simulation(g,10000,123)
    assert np.all(s.scores[:,0]!=s.scores[:,1])
    assert abs(s.scores[:,0].mean()-120)<1
    assert abs(np.cov(s.scores.T)[0,1]-45)<8
    for i,team in enumerate(('H','A')):
        ids=[p.player_id for p in g.players if p.team==team]+['__other__:'+team]
        np.testing.assert_array_equal(sum(s.players[p]['points'] for p in ids),s.scores[:,i])
    assert not s.price([Leg('total','over',200.5)])['certified']


@pytest.mark.parametrize('key,value',[
    ('mean_fit_cutoff','2026-11-04'),('variance_cutoff','2026-11-05'),
    ('features_asof','2026-11-04'),('home','wrong'),('game_id','wrong'),
    ('source_sha256','bad'),('covariance',[[1,2],[2,1]])])
def test_bridge_rejects_invalid_provenance(key,value,bridge_game):
    g=bridge_game;law=dict(g.context['score_law']);law[key]=value
    with pytest.raises(ValueError):
        replace(g,context=dict(g.context,score_law=law))


def test_precision_is_streamed_and_consistent_for_nested_queries():
    e=Engine([fixture()],simulations=1000)
    a,b=Leg('total','over',200.5),Leg('total','over',220.5)
    p=e.price('test',[a,b,b])
    q=e.price('test',[b])
    assert p['simulations']==100000 and p['batches']==11
    assert not p['screening_only']
    assert p['joint_p']==p['marginals'][1]['p']==q['joint_p']
    assert p['marginals'][1]['mc_interval']==q['joint_mc_interval']
    assert e.simulate('test').n==1000  # no retained 100k full-game table
    assert e.simulate('test').price([b])['screening_only']
    for m in p['marginals']:
        assert abs(sum(m[k] for k in ('p_win','p_loss','p_push','p_void'))-1)<1e-12


def test_histogram_contract_settlement_matches_direct_integer_masks():
    from .bridge_evaluate import cdf_table,cdf_probability,probability
    scores=np.array([[100,90],[90,100],[110,90],[90,110],[105,100],[100,105]])
    table=cdf_table(scores)
    for market in ('ML','SPREAD','TOTAL','TEAM_TOTAL'):
        sides=('home','away') if market in ('ML','SPREAD') else ('over','under')
        lines=(0.,5.,-5.,5.5,-5.5) if market in ('ML','SPREAD') else (190.,200.,210.,200.5)
        for side in sides:
            for line in lines:
                for team in ('home','away'):
                    c=dict(market=market,selection=side,line=line,team=team)
                    assert cdf_probability(table,c)==probability(scores,c)


def test_score_law_rejects_nonbasketball_budget_replacement(bridge_game):
    game=bridge_game
    with pytest.raises(ValueError):
        replace(game,sport='nhl')


@pytest.mark.parametrize('key,value',[('mean',[121.,110.]),('mean_fit_cutoff','2026-10-30'),('source','unreviewed.parquet')])
def test_structurally_valid_forged_law_is_rejected(bridge_game,key,value):
    law=dict(bridge_game.context['score_law']);law[key]=value
    with pytest.raises(ValueError):
        replace(bridge_game,context=dict(bridge_game.context,score_law=law))


def test_target_game_outcomes_cannot_enter_bridge(bridge_game):
    from .scorelaw import resolve
    row=dict(resolve(bridge_game.context['score_law']))
    row.update(home_score=500,away_score=0,residual=[10000,-10000])
    law=bridge_game.context['score_law']
    perturbed=attach(replace(bridge_game,context={}),row,source=law['source'],source_sha256=law['source_sha256'])
    assert perturbed.context['score_law']==law


def test_source_content_change_invalidates_cached_provenance(bridge_game):
    from pathlib import Path
    source=Path(bridge_game.context['score_law']['source'])
    with source.open('ab') as f:
        f.write(b'changed')
    with pytest.raises(ValueError,match='checksum changed'):
        replace(bridge_game)


def test_native_cbb_spread_is_margin_threshold_not_handicap():
    from .bridge_evaluate import native_cbb_contract
    from .backtest import truth
    row=dict(home='H',away='A',home_score=70,away_score=73)
    r=dict(kind='spread',selected_side='away_or_under',line=-4.5,game_id='1',
        game_day='2026-11-04',p=.6,y=0)
    c=native_cbb_contract(r)
    assert c['line']==-4.5
    assert truth(row,Leg('spread',c['selection'],c['line']))==r['y']
    c=native_cbb_contract(dict(r,selected_side='home_or_over',y=1))
    assert c['line']==4.5
    assert truth(row,Leg('spread',c['selection'],c['line']))==1

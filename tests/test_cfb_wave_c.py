import copy
import numpy as np
import pytest
from models.v2.cfb.core import build
from models.v2.cfb.data import parse_summary
from models.v2.cfb.games import odds
from models.v2.cfb.metrics import bootstrap,reliability


def fixture_panel():
    games=[];players=[]
    for i,date in enumerate(['2024-09-01','2024-09-08','2024-09-15','2024-09-22','2024-09-29']):
        g={'event':str(i),'date':date,'kickoff':date+'T18:00Z','season':2024,'completed':True,'neutral':False,'indoor':False,'venue':{},'odds':[],'teams':[{'id':'a','opponent':'b','home':True,'score':21,'abbr':'A','stats':{}},{'id':'b','opponent':'a','home':False,'score':14,'abbr':'B','stats':{}}]}
        games.append(g)
        players.append(dict(event=str(i),date=date,season=2024,team='a',player_id='p',display='Player',position='QB',player_pass_yds=100+i*10,attempts=20))
    return games,players


def test_future_outcomes_cannot_change_earlier_features():
    games,players=fixture_panel();before=build(games,players)
    changed=copy.deepcopy(players);changed[-1]['player_pass_yds']=99999
    after=build(games,changed)
    cols=[c for c in before.columns if c!='y']
    assert before[cols].equals(after[cols])
    assert (before.features_asof<before.date).all()


def test_same_day_games_never_enter_history():
    games,players=fixture_panel();games[-1]['date']=games[-2]['date'];players[-1]['date']=players[-2]['date']
    frame=build(games,players)
    assert frame.loc[frame.event.isin(['3','4']),'prior_mean'].nunique()==1
    assert (frame.features_asof<frame.date).all()


def test_more_less_cluster_gains_equal():
    groups=['a','a','b','b'];d=np.array([.1,-.1,.2,-.2])
    result=bootstrap(groups,d,draws=4000)[0]
    assert result=={'gain':0.,'lo':0.,'hi':0.}
    y=np.array([0,1,1]);p=np.array([.1,.9,.6])
    assert reliability(y,p)['ece']==pytest.approx(reliability(1-y,1-p)['ece'])


def test_home_spread_orientation_and_no_vig():
    game={'odds':[{'spread':7.5,'overUnder':50.5,'homeTeamOdds':{'favorite':False,'spreadOdds':-110},'awayTeamOdds':{'favorite':True,'spreadOdds':-110},'overOdds':-105,'underOdds':-115}]}
    out=odds(game)
    assert out['home_spread']==7.5
    assert out['spread_nv']==pytest.approx(.5)
    assert out['total_nv']<.5
    assert not out['timing_certified']


def test_missing_daily_data_writes_nothing(monkeypatch,tmp_path):
    from models.v2.cfb import predict_daily
    monkeypatch.setattr(predict_daily,'load',lambda:([],[]))
    monkeypatch.setattr(predict_daily,'ROOT',tmp_path)
    monkeypatch.setattr('sys.argv',['predict_daily.py','--date','2026-10-31'])
    assert predict_daily.main()==1
    assert not list(tmp_path.rglob('*'))


def test_parser_separates_passing_completions_and_attempts():
    obj={'header':{'id':'1','season':{'year':2024},'competitions':[{'date':'2024-09-08T01:00Z','competitors':[{'id':'a','team':{},'homeAway':'home','score':'21'},{'id':'b','team':{},'score':'14'}],'status':{'type':{'completed':True}}}]},'boxscore':{'players':[{'team':{'id':'a'},'statistics':[{'name':'passing','labels':['C/ATT','YDS','TD'],'athletes':[{'athlete':{'id':'p','displayName':'QB'},'stats':['18/30','225','2']}]}]}]}}
    games,rows=parse_summary(obj)
    assert games[0]['date']=='2024-09-07'
    assert rows[0]['player_pass_completions']==18
    assert rows[0]['attempts']==30
    assert rows[0]['position']=='QB'


def test_current_game_category_does_not_change_prior_position():
    games,players=fixture_panel()
    before=build(games,players)
    players[-1]['position']='REC_PROXY'
    after=build(games,players)
    assert before.position.tolist()==after.position.tolist()
    assert before.opp_allowed.tolist()==after.opp_allowed.tolist()


def test_count_export_has_mass_and_distinct_incumbent():
    import pandas as pd
    from models.v2.cfb.core import FEATURES
    from models.v2.cfb.model import fit_model,export_distribution,over
    rng=np.random.default_rng(5)
    n=200
    frame=pd.DataFrame({k:np.ones(n) for k in FEATURES})
    frame['prior_mean']=rng.uniform(1,6,n);frame['baseline_exposure']=5
    frame['position']='REC_PROXY';frame['date']='2024-09-01';frame['features_asof']='2024-08-25'
    frame['y']=rng.poisson(frame.prior_mean.to_numpy())
    obj=fit_model(frame,'player_receptions','baseline')
    one=frame.iloc[:1]
    exported=export_distribution(obj,one)
    assert sum(exported['pmf'])>=.999
    assert 0<over(obj,one,[3.5])[0]<1
    assert exported['train_max_date']=='2024-09-01'


def test_current_roster_can_bridge_transfer_before_first_new_team_game():
    games,players=fixture_panel()
    future=copy.deepcopy(games[-1]);future.update(event='future',date='2024-10-06',completed=False)
    future['teams'][0].update(id='c',abbr='C',roster=[{'id':'p','displayName':'Player','position':{'abbreviation':'QB'}}])
    future['teams'][1].update(opponent='c')
    games.append(future)
    frame=build(games,players,future_date='2024-10-06')
    row=frame[frame.event=='future'].iloc[0]
    assert row.team=='c'
    assert row.new_team==1
    assert row.baseline_exposure==pytest.approx(2.5)
    assert row.features_asof=='2024-09-29'


def test_future_trained_artifact_cannot_write_daily(monkeypatch,tmp_path):
    import pickle
    from models.v2.cfb import predict_daily
    artifact_dir=tmp_path/'artifacts';artifact_dir.mkdir()
    model={'train_max_date':'2026-10-31'}
    (artifact_dir/'models.pkl').write_bytes(pickle.dumps({'player_pass_yds':{'candidate':model,'baseline':model}}))
    (artifact_dir/'games.pkl').write_bytes(pickle.dumps({'margin':model,'total':model}))
    monkeypatch.setattr(predict_daily,'HERE',tmp_path)
    monkeypatch.setattr(predict_daily,'ROOT',tmp_path)
    monkeypatch.setattr(predict_daily,'load',lambda:([{'date':'2026-10-31','completed':False}],[]))
    monkeypatch.setattr('sys.argv',['predict_daily.py','--date','2026-10-31'])
    assert predict_daily.main()==1
    assert not (tmp_path/'data/predictions').exists()


def test_live_cfb_panels_are_offload_protected():
    from research.ops.drive_offload import ROOT, in_keep_raw
    assert in_keep_raw(ROOT / 'data/raw/cfb/games.jsonl')
    assert in_keep_raw(ROOT / 'data/raw/cfb/players.jsonl')
    assert in_keep_raw(ROOT / 'data/raw/cfb/summary/123.json')
    for tree in ('nba_box', 'nfl_v2', 'nhl_box', 'games_v2'):
        assert in_keep_raw(ROOT / 'data/raw' / tree / 'source.json')


def test_cfb_final_snapshot_wins_over_scheduled_snapshot(tmp_path, monkeypatch):
    import json
    from models.v2.cfb import data
    monkeypatch.setattr(data, 'RAW', tmp_path)
    (tmp_path / 'summary').mkdir()
    (tmp_path / 'scoreboard').mkdir()
    snapshots = tmp_path / 'summary_snapshots' / '1'
    snapshots.mkdir(parents=True)
    def event(completed, score):
        return {'header': {'id': '1', 'season': {'year': 2026}, 'competitions': [{
            'date': '2026-11-21T20:00Z', 'status': {'type': {'completed': completed}},
            'competitors': [{'id': '1', 'homeAway': 'home', 'score': score, 'team': {}},
                            {'id': '2', 'homeAway': 'away', 'score': '0', 'team': {}}]}]}}
    (tmp_path / 'summary' / '1.json').write_text(json.dumps(event(False, '0')))
    (snapshots / '01.json').write_text(json.dumps(event(True, '21')))
    (snapshots / '02.json').write_text(json.dumps(event(False, '0')))
    games, players = data.build()
    assert len(games) == 1 and games[0]['completed']
    assert games[0]['teams'][0]['score'] == 21
    assert players == []


def test_cfb_early_empty_board_is_refreshed(tmp_path):
    import datetime as dt
    import json
    from models.v2.cfb.data import board_needs_refresh
    path = tmp_path / '20261121.json'
    path.write_text(json.dumps({'events': []}))
    path.with_suffix('.receipt.json').write_text(json.dumps({'fetched': '2026-11-20T12:00:00+00:00'}))
    assert board_needs_refresh(path, dt.date(2026, 11, 21), dt.date(2026, 11, 28))
    path.with_suffix('.receipt.json').write_text(json.dumps({'fetched': '2026-11-22T12:00:00+00:00'}))
    assert not board_needs_refresh(path, dt.date(2026, 11, 21), dt.date(2026, 11, 28))


def test_daily_feature_optimization_preserves_target_rows():
    games, players = fixture_panel()
    full = build(games, players)
    daily = build(games, players, future_date='2024-09-29')
    expected = full[full.date == '2024-09-29'].reset_index(drop=True)
    assert daily.reset_index(drop=True).equals(expected)


def test_incremental_panel_matches_full_feature_rows():
    games, players = fixture_panel()
    full = build(games, players)
    later = build(games, players, output_start='2024-09-29')
    assert later.reset_index(drop=True).equals(full[full.date >= '2024-09-29'].reset_index(drop=True))

import copy
import numpy as np
import pandas as pd
import pytest
from engine.matchup.cfb_granular import build,estimate,implied_totals,enabled,GROUPS
from scripts.matchup_q_eval import fit_correction,tiers

def fixture():
    games=[];players=[]
    for i,day in enumerate(['2025-09-01','2025-09-08','2025-09-08','2025-09-15']):
        event=str(i);games.append(dict(event=event,date=day,completed=True,teams=[dict(id='A',opponent='B',score=20+i),dict(id='B',opponent='A',score=7)]))
        for pid,tid in [('1','A'),('2','B')]:
            players.append(dict(event=event,date=day,team=tid,player_id=pid,carries=10+i,player_rush_yds=40+5*i,attempts=None,player_pass_yds=None,player_reception_yds=None))
    return games,players

def test_same_day_and_future_mutation():
    games,players=fixture();before=build(games,players);p2=copy.deepcopy(players);g2=copy.deepcopy(games)
    for r in p2:
        if r['date']>='2025-09-08':r['carries']=10000;r['player_rush_yds']=-9999
    for g in g2:
        if g['date']>='2025-09-08':g['teams'][0]['score']=10000
    after=build(g2,p2)
    assert [r for r in before if r['date']<='2025-09-08']==[r for r in after if r['date']<='2025-09-08']
    assert all(r['feature_max_date'] is None or r['feature_max_date']<r['date'] for r in before)

def test_current_outcome_does_not_define_archetype():
    games,players=fixture();a=build(games,players)
    players[2]['attempts']=70
    b=build(games,players)
    assert [r for r in a if r['date']<='2025-09-08']==[r for r in b if r['date']<='2025-09-08']

def test_priors_and_decay():
    assert estimate([],'2025-09-01','player_rush_yds')==(4.5,12.,True)
    old=[dict(date='2024-01-01',carries=100,player_rush_yds=2000)]
    new=[dict(date='2025-08-31',carries=100,player_rush_yds=2000)]
    assert abs(estimate(old,'2025-09-01','player_rush_yds')[0]-4.5)<abs(estimate(new,'2025-09-01','player_rush_yds')[0]-4.5)

def test_home_spread_sign():
    assert implied_totals(56,-14)==(35,21)
    assert implied_totals(56,14)==(21,35)
    assert implied_totals(None,3) is None
    with pytest.raises(ValueError):implied_totals(56,np.nan)

def test_flags_off(monkeypatch):
    for group in GROUPS:
        monkeypatch.delenv('MATCHUP_Q_'+group,raising=False);assert not enabled(group)
    monkeypatch.setenv('MATCHUP_Q_RATE','1');assert enabled('RATE')

def test_future_fit_rejected():
    f=pd.DataFrame(dict(date=['2025-09-08'],p=[.5],y_binary=[1],x=[2]))
    with pytest.raises(AssertionError):fit_correction(f,f,['x'],'2025-09-08')

def test_tiers_boundaries():
    out=tiers(np.array([1,0,1]),np.array([.6,.7,.85]))
    assert [v['n'] for v in out.values()]==[1,1,1]
    assert out['85+']['hit']==1

def test_pbp_raw_aggregation_and_no_play_exclusion(tmp_path):
    from engine.matchup.cfb_playbyplay import aggregate,COLS
    import pyarrow as pa
    import pyarrow.parquet as pq
    plays=[]
    for i in range(4):
        r={c:None for c in COLS};r.update(game_id='g',game_play_number=i,pos_team_id='A',def_pos_team_id='B',period=1,down=1,distance=10,pos_score_diff_start=0,rush=True,statYardage=6,yds_rushed=6,pass_attempt=False,penalty_no_play=False,kneel_down=False,text='runner rush',rusher_player_id='1',**{'clock.minutes':10,'clock.seconds':50-10*i,'drive.id':'d','start.yardsToEndzone':30})
        if i==2:r['penalty_no_play']=True
        if i==3:r['pos_score_diff_start']=28
        plays.append(r)
    path=tmp_path/'plays.parquet';pq.write_table(pa.Table.from_pylist(plays),path)
    own,defense,player=aggregate(path)
    assert own.iloc[0]['n']==2
    assert own.iloc[0].run_success==2
    assert own.iloc[0].clock_n==1
    assert defense.iloc[0].run_yards==12
    assert player.iloc[0].player_id=='1'

def test_pbp_same_date_mutation():
    from engine.matchup.cfb_playbyplay import build as pbp_build
    games,players=fixture();records=[];playerrecords=[]
    for g in games:
        for t in g['teams']:
            records.append(dict(game_id=g['event'],team=t['id'],n=50,run_n=30,pass_n=20,run_yards=120,pass_yards=140,clock_n=40,clock_sum=1000))
        for pid,tid in [('1','A'),('2','B')]:playerrecords.append(dict(game_id=g['event'],team=tid,player_id=pid,kind='rush',n=10,run_n=10,scramble_n=1))
    a=pd.DataFrame(records);b=pd.DataFrame(playerrecords)
    x=pbp_build(games,players,a,a,b)
    a.loc[a.game_id.isin(['1','2','3']),'run_yards']=999999
    b.loc[b.game_id.isin(['1','2','3']),'n']=999999
    y=pbp_build(games,players,a,a,b)
    pd.testing.assert_frame_equal(x[x.date<='2025-09-08'],y[y.date<='2025-09-08'])
    assert (x.pbp_asof.dropna()<x.loc[x.pbp_asof.notna(),'date']).all()

def test_pbp_flags_default_off(monkeypatch):
    from engine.matchup.cfb_playbyplay import GROUPS as groups,enabled as active
    for group in groups:
        monkeypatch.delenv('MATCHUP_Q_'+group,raising=False);assert not active(group)

def test_specific_same_day_mutation_and_flags(monkeypatch):
    from engine.matchup.cfb_specific import build as specific_build,enabled as specific_enabled,GROUPS as groups
    games,players=fixture();records=[];playerrecords=[]
    for g in games:
        for t in g['teams']:records.append(dict(game_id=g['event'],team=t['id'],n=50,run_n=30,rush_n=30,rush_yards=120,pass_n=20,pass_yards=140,pull_games=1,pulls=0,havoc_n=5))
        for pid in ['1','2']:playerrecords.append(dict(game_id=g['event'],player_id=pid,kind='rush',n=10,garbage=2))
    a=pd.DataFrame(records);b=pd.DataFrame(playerrecords)
    x=specific_build(games,players,a,a,b)
    a.loc[a.game_id.isin(['1','2','3']),['pulls','havoc_n']]=99999
    b.loc[b.game_id.isin(['1','2','3']),'garbage']=99999
    y=specific_build(games,players,a,a,b)
    pd.testing.assert_frame_equal(x[x.date<='2025-09-08'],y[y.date<='2025-09-08'])
    for group in groups:
        monkeypatch.delenv('MATCHUP_Q_'+group,raising=False);assert not specific_enabled(group)

def test_forecast_vintage_and_indoor_gate(monkeypatch):
    from engine.matchup.cfb_weather import fixed_lead,vector,enabled as weather_enabled,GROUPS as groups
    assert fixed_lead('2026-09-19T20:00:00+00:00')=='2026-09-17T20:00:00+00:00'
    assert fixed_lead('2026-09-19T20:00:00+00:00','2026-09-17T19:59:59+00:00') is None
    assert fixed_lead('2026-09-19T20:00:00+00:00','2026-09-17T20:00:00+00:00') is not None
    assert fixed_lead('2026-09-19T20:00:00+00:00',indoor=True) is None
    assert fixed_lead('2026-09-19T20:00:00+00:00',kind='observed') is None
    assert vector(None,20,1,10,.3,10) is None
    for group in groups:
        monkeypatch.delenv('MATCHUP_Q_'+group,raising=False);assert not weather_enabled(group)

def test_empirical_league_pool_is_a_shrunk_prior():
    from engine.matchup.cfb_playbyplay import rate
    assert rate({},'yards','plays',5,20)==5
    pooled={'_league':{'yards':1000,'plays':100}}
    assert 5<rate(pooled,'yards','plays',5,20)<10
    assert estimate([],'2025-09-01','player_rush_yds',league_prior=(6,15))==(6,15,True)

def test_real_snapshot_cannot_see_post_quote_games():
    from engine.matchup.cfb_replay import snapshot
    # Existing source quote IDs need not match this toy fixture; pass the real
    # quote target ID while retaining tiny toy game/player histories.
    import json
    from pathlib import Path
    target=json.loads(next(Path('research/loop_runs/gap_register_2026-10-30/I_CFB_POSTED_ROWS.jsonl').open()))['game_id']
    games,players=fixture()
    games[0]['date']='2026-09-01';games[1]['date']='2026-09-12';games[2]['date']='2026-09-15';games[3]['date']='2026-09-19';games[3]['event']=target
    for i,g in enumerate(games):
        for r in players[2*i:2*i+2]:r['date']=g['date'];r['event']=g['event']
    a=snapshot(games,players,build)
    for r in players:
        if r['date']>='2026-09-14':r['carries']=10000;r['player_rush_yds']=-99999
    b=snapshot(games,players,build)
    pd.testing.assert_frame_equal(a,b)
    assert (a.feature_max_date<'2026-09-14').all()

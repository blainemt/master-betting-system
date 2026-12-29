import numpy as np
import pandas as pd
import pytest
from engine.matchup.nfl_P2_situations import aggregate_plays,build_features,History,FLAGS,enabled,valid_receipt,weather_values,PBP_COLS
from engine.matchup.nfl_granular import offset_predict


def plays():
 rows=[]
 def add(pid,**kw):
  r={c:0 for c in PBP_COLS};r.update(game_id='2024_01_A_B',play_id=pid,posteam='A',defteam='B',receiver_player_id=None,rusher_player_id=None,passer_player_id=None,play_type='pass',qtr=2,half_seconds_remaining=100,yardline_100=15,air_yards=5,pass_attempt=1,complete_pass=1,receiver_player_id_dummy=None);r.update(kw);rows.append(r)
 add(1,receiver_player_id='r',air_yards=16,yards_after_catch=4,down=3)
 add(2,rusher_player_id='q',play_type='run',rush_attempt=1,pass_attempt=0,complete_pass=0,qb_scramble=1,rushing_yards=8,yardline_100=4)
 add(3,rusher_player_id='q',play_type='run',rush_attempt=1,pass_attempt=0,complete_pass=0,rushing_yards=3,yardline_100=3)
 add(4,rusher_player_id='q',play_type='run',rush_attempt=1,pass_attempt=0,complete_pass=0,qb_kneel=1,rushing_yards=-1)
 add(5,receiver_player_id='r',play_type='no_play')
 return pd.DataFrame(rows)


def fixture_panel():
 pp=[];raw=[];gs=[]
 for i,date in enumerate(['2024-09-01','2024-09-08','2024-09-15']):
  gid=f'2024_{i+1:02d}_A_B';p=plays();p['game_id']=gid;pp.append(p)
  for pid,pos in [('r','WR'),('q','QB')]:raw.append(dict(game_id=gid,player_id=pid,position=pos,team='A',date=date))
  gs.append(dict(game_id=gid,gameday=date,home_team='B',away_team='A',home_rest=7,away_rest=7,location='Home',surface='grass',roof='outdoors',stadium_id='BAL00',gametime='13:00'))
 return pd.DataFrame(raw),pd.DataFrame(gs).set_index('game_id',drop=False),pd.concat(pp)


def test_actual_situation_denominators_and_kneels():
 o,t=aggregate_plays(plays());r=o.set_index('player_id');assert r.loc['r','rz_target']==1;assert r.loc['r','ez_target']==1
 assert r.loc['r','third_target']==1;assert r.loc['r','two_target']==1
 assert r.loc['q','carry']==2;assert r.loc['q','gl_carry']==2;assert r.loc['q','scramble']==1;assert r.loc['q','designed']==1
 assert r.loc['q','scramble_yards']==8;assert r.loc['q','designed_yards']==3
 assert t.iloc[0].team_carry==2;assert t.iloc[0].team_rz==1


def test_same_day_and_future_mutation_invariance():
 raw,g,p=fixture_panel();o,t=aggregate_plays(p);a=build_features(raw,g,o,t)
 future=p.game_id.ne('2024_01_A_B');p.loc[future,'yards_after_catch']=1000;p.loc[future,'rushing_yards']=1000
 o,t=aggregate_plays(p);b=build_features(raw,g,o,t)
 pd.testing.assert_frame_equal(a.iloc[:4].reset_index(drop=True),b.iloc[:4].reset_index(drop=True))
 assert not a.iloc[4:].equals(b.iloc[4:])
 assert (a.P2_feature_date<a.game_id.map(g.gameday)).all()
 assert np.isfinite(a.select_dtypes('number')).all().all()


def test_history_same_day_query_forbidden():
 h=History();h.add('a',pd.Timestamp('2024-01-01'),{'x':2})
 with pytest.raises(AssertionError):h.get('a',pd.Timestamp('2024-01-01'))
 assert h.get('a',pd.Timestamp('2024-02-26'))['x']==pytest.approx(1.)


def test_new_team_spell_does_not_reuse_prior_team():
 raw,g,p=fixture_panel();raw.loc[raw.game_id.eq('2024_02_A_B'),'team']='B';o,t=aggregate_plays(p)
 f=build_features(raw,g,o,t);assert f[f.game_id.eq('2024_03_A_B')].P2_history_games.eq(0).all()


def test_all_switches_default_off(monkeypatch):
 for flag in FLAGS:monkeypatch.delenv('MATCHUP_P2_'+flag.upper(),raising=False);assert not enabled(flag)


def receipt():
 return dict(issued_at='2024-09-01T12:00:00Z',captured_at='2024-09-01T12:01:00Z',game_id='g',kind='forecast',source='Open-Meteo',pregame=True,roof='outdoors',wind_mph=20,precip_mm=1,temp_f=42)


def test_receipt_provenance_blocks_reanalysis_and_future():
 r=receipt();args=('2024-09-01T13:00:00Z','2024-09-01T17:00:00Z','g','forecast');assert valid_receipt(r,*args)
 for changes in [dict(reanalysis=True),dict(issued_at='2024-09-02T12:00:00Z'),dict(captured_at='2024-09-02T12:00:00Z'),dict(game_id='wrong'),dict(pregame=False),dict(issued_at='2024-09-01T12:00:00')]:assert not valid_receipt(r|changes,*args)
 assert weather_values(r,*args[:3])['wind_mph']==20
 assert weather_values(r|dict(roof='closed'),*args[:3])['wind_mph']==0
 assert weather_values(r|dict(wind_mph=float('nan')),*args[:3]) is None


def test_fit_same_date_rejected():
 d=pd.DataFrame(dict(date=['2024-01-01']*3,truth=[0,1,0],market_p=[.4,.5,.6],x=[1,2,3]))
 with pytest.raises(AssertionError):offset_predict(d,d,['x'])


def test_crew_rates_require_receipt_and_exclude_same_day():
 from scripts.matchup_P2_context import crew_tendency
 h=pd.DataFrame(dict(gameday=['2024-08-01','2024-09-01'],referee=['Crew A']*2,penalty=[10,9999],plays=[100,100]))
 r=receipt()|dict(kind='crew_assignment',referee='Crew A')
 args=('2024-09-01T13:00:00Z','2024-09-01T17:00:00Z','g')
 a=crew_tendency(h,r,*args);h.loc[1,'penalty']=0;b=crew_tendency(h,r,*args);assert a==b;assert a['feature_max_date']=='2024-08-01'
 assert crew_tendency(h,r|dict(pregame=False),*args) is None


def test_ol_and_coordinator_effective_date_gate():
 from scripts.matchup_P2_context import dated_context
 args=('2024-09-01T13:00:00Z','2024-09-01T17:00:00Z','g','ol_injury')
 r=receipt()|dict(kind='ol_injury',effective_at='2024-08-31T12:00:00Z',facts={'LT':'out'})
 assert dated_context(r,*args)=={'LT':'out'}
 assert dated_context(r|dict(effective_at='2024-09-02T12:00:00Z'),*args) is None
 assert dated_context(r|dict(issued_at='2024-09-02T12:00:00Z'),*args) is None


def test_us_neutral_venue_is_not_international():
 raw,g,p=fixture_panel();g['location']='Neutral';o,t=aggregate_plays(p)
 assert build_features(raw,g,o,t).international.eq(0).all()
 g['stadium_id']='LON00';assert build_features(raw,g,o,t).international.eq(1).all()

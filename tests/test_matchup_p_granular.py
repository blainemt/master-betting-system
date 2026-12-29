import pandas as pd
import numpy as np
from engine.matchup.nfl_granular import build_features,archetype,enabled,GROUPS,offset_predict

def fixture():
 rows=[]
 for date,gid,y in [('2025-09-01','a',40),('2025-09-08','b',60),('2025-09-15','c',80)]:
  rows.append(dict(date=date,game_id=gid,player_id='x',position='WR',team='A',receiving_yards=y,targets=5,receiving_air_yards=70,carries=0,rushing_yards=0))
 return pd.DataFrame(rows),pd.DataFrame([dict(game_id=i,home_team='A',away_team='B') for i in 'abc']).set_index('game_id')

def test_future_mutation_no_leakage():
 raw,g=fixture();a=build_features(raw,g);raw.loc[raw.date>='2025-09-08',['receiving_yards','targets','receiving_air_yards']]=99999;b=build_features(raw,g)
 pd.testing.assert_frame_equal(a.iloc[:2],b.iloc[:2]);assert (a.feature_date<pd.Series(['2025-09-01','2025-09-08','2025-09-15'])).all()

def test_default_off(monkeypatch):
 for name in GROUPS:monkeypatch.delenv('MATCHUP_P_'+name.upper(),raising=False);assert not enabled(name)

def test_archetype():
 assert archetype('WR',13,0)=='WR_deep';assert archetype('WR',6,0)=='WR_short';assert archetype('RB',0,13)=='RB_lead'

def test_offset_future_rejected():
 import pytest
 d=pd.DataFrame(dict(date=['2025-09-08'],market_p=[.5],truth=[1],x=[1]))
 with pytest.raises(AssertionError):offset_predict(d,d,['x'])

def test_same_date_batch():
 raw,g=fixture();raw.loc[1,'date']=raw.loc[0,'date'];a=build_features(raw,g)
 assert a.iloc[0].feature_date==a.iloc[1].feature_date=='1900-01-01'

def test_constant_design_keeps_market_anchor():
 d=pd.DataFrame(dict(date=['2025-09-01']*6,market_p=[.5]*6,truth=[0,1,0,1,0,1],x=[2]*6))
 v=pd.DataFrame(dict(date=['2025-09-08'],market_p=[.85],truth=[1],x=[2]))
 assert np.allclose(offset_predict(d,v,['x']),[.85])

def test_candidate_gate_and_kill_switch(monkeypatch):
 from engine.matchup.nfl_granular import apply_candidate
 import pytest
 monkeypatch.delenv('MATCHUP_P_COMBINED',raising=False)
 assert apply_candidate('combined',.7,.6)==.7
 monkeypatch.setenv('MATCHUP_P_COMBINED','1');assert apply_candidate('combined',.7,.6)==.6
 with pytest.raises(ValueError):apply_candidate('combined',.7,float('nan'))
 monkeypatch.setenv('MATCHUP_P_COMBINED','0');assert apply_candidate('combined',.7,.6)==.7
